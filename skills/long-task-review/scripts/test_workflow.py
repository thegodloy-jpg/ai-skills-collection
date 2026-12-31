"""Offline behavioral tests for the long-task controller and reviewer."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import reviewctl


SCRIPTS = Path(__file__).resolve().parent
CONTROL = SCRIPTS.parents[1] / "long-task-control" / "scripts" / "taskctl.py"
REVIEW = SCRIPTS / "reviewctl.py"

TASK = {
    "task_id": "synthetic-perf",
    "goal": "Validate short and long workloads before reusable-module extraction.",
    "target": "253",
    "verification": "Matched whole-model results and repeated-output evidence.",
    "constraints": ["Every benchmark uses the authorized target."],
    "stop_or_replan": "Replan if repeated local changes lack whole-model benefit.",
    "stages": [
        {
            "id": "performance",
            "outcome": "Measure both workloads and confirm repeatability.",
            "required_evidence": ["short", "long", "precision"],
        },
        {
            "id": "reuse",
            "outcome": "Check the extraction against its integration test.",
            "required_evidence": ["integration"],
        },
    ],
}


def evidence(item_id, result, summary):
    return {
        "id": item_id,
        "result": result,
        "summary": summary,
        "reference": f"synthetic://receipt/{item_id}",
    }


SHORT = evidence("short", "pass", "Short whole-model throughput +4%.")
LONG = evidence("long", "pass", "Long-workload same-target result is complete.")
PRECISION = evidence("precision", "pass", "Repeated output is identical.")
LOCAL = evidence("sync", "pass", "53.55% fewer sync calls and TPS changed <0.25%.")
NONDETERMINISM = evidence(
    "precision", "fail", "Two repeated 16K requests diverged in the control group."
)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory(prefix="long-task-workflow-")
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.task_dir = self.root / "synthetic task"
        self.file_number = 0

    def json_file(self, payload):
        self.file_number += 1
        file = self.root / f"input-{self.file_number}.json"
        file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return file

    def cli(self, script, command, *arguments, exit_code=0):
        environment = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        result = subprocess.run(
            [
                sys.executable,
                str(script),
                command,
                "--task-dir",
                str(self.task_dir),
                *(str(value) for value in arguments),
            ],
            cwd=self.root,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
            check=False,
        )
        self.assertEqual(
            result.returncode, exit_code,
            f"{script.name} {command}: stdout={result.stdout!r}, stderr={result.stderr!r}",
        )
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError:
            self.fail(f"{script.name} {command} did not return JSON: {result.stdout!r}")

    def task(self, command, *arguments, exit_code=0):
        return self.cli(CONTROL, command, *arguments, exit_code=exit_code)

    def initialize(self, payload=None, *, exit_code=0):
        return self.task(
            "init", "--input", self.json_file(TASK if payload is None else payload),
            exit_code=exit_code,
        )

    def checkpoint(
        self, *items, next_action="Run the next workload", stage="performance",
        expected_until=None, now=None, expected_revision=1,
    ):
        checkpoint = {
            "stage": stage,
            "summary": "Synthetic checkpoint for offline verification.",
            "next_action": next_action,
            "evidence": list(items),
        }
        if expected_until is not None:
            checkpoint["expected_until"] = expected_until
        arguments = [
            "--input", self.json_file(checkpoint),
            "--expected-revision", expected_revision,
        ]
        if now is not None:
            arguments += ["--now", now]
        return self.task("checkpoint", *arguments)

    def check(self, action, target="253", *, allowed=True):
        result = self.task(
            "check", "--action", action, "--target", target,
            exit_code=0 if allowed else 2,
        )
        self.assertEqual(result["status"], "allowed" if allowed else "denied")
        if not allowed:
            self.assertTrue(result["issues"], "Denied actions must explain what is missing.")
        return result

    def review(
        self, trigger="manual", decision="continue", *, ids=("short",),
        next_action=None, now=None, status="completed", exit_code=0,
    ):
        fixture = self.json_file({
            "decision": decision,
            "reason": "Offline review of a synthetic checkpoint.",
            "evidence": list(ids),
            "next_action": next_action,
        })
        arguments = ["--trigger", trigger, "--fixture", fixture]
        if now is not None:
            arguments += ["--now", now]
        result = self.cli(REVIEW, "run", *arguments, exit_code=exit_code)
        self.assertEqual(result["status"], status, result)
        return result

    def apply(self, review, disposition="accept", *, next_action=None, exit_code=0):
        arguments = [
            "--review-id", review["review_id"],
            "--disposition", disposition,
            "--reason", "Offline check of whether the decision can be applied.",
        ]
        if next_action is not None:
            arguments += ["--next-action", next_action]
        return self.task("apply-review", *arguments, exit_code=exit_code)

    def created_at(self):
        timestamp = self.task("status")["created_at"]
        return datetime.fromisoformat(timestamp.replace("Z", "+00:00"))

    def contract_hash(self):
        return hashlib.sha256((self.task_dir / "TASK.md").read_bytes()).hexdigest()

    def test_start_requires_an_executable_acceptance_contract(self):
        incomplete = {**TASK, "verification": " "}
        self.initialize(incomplete, exit_code=2)
        self.initialize()
        self.check("experiment")

    def test_target_change_rejects_old_launch_and_previous_review(self):
        self.initialize()
        self.checkpoint(SHORT)
        old_review = self.review()
        self.task(
            "update",
            "--input", self.json_file({"target": "252"}),
            "--expected-revision", "1",
        )
        self.check("experiment", "253", allowed=False)
        stale_launch = self.task(
            "check", "--action", "experiment", "--target", "252",
            "--expected-revision", "1", exit_code=2,
        )
        self.assertEqual(stale_launch["status"], "denied")
        self.assertIn("revision", json.dumps(stale_launch["issues"]))
        fresh_launch = self.task(
            "check", "--action", "experiment", "--target", "252",
            "--expected-revision", "2",
        )
        self.assertEqual(fresh_launch["status"], "allowed")
        self.apply(old_review, exit_code=2)
        self.task(
            "update",
            "--input", self.json_file({"target": "253"}),
            "--expected-revision", "1",
            exit_code=2,
        )
        self.check("experiment", "252")

    def test_short_workload_win_cannot_authorize_reusable_module_stage(self):
        self.initialize()
        self.checkpoint(SHORT)
        favorable_review = self.review("phase-change")
        self.apply(favorable_review)
        result = self.check("phase-change", allowed=False)
        self.assertIn("long", json.dumps(result["issues"], ensure_ascii=False).lower())
        self.task("advance", "--target", "253", exit_code=2)

    def test_replan_changes_next_experiment_without_authoring_a_new_contract(self):
        self.initialize()
        self.checkpoint(SHORT, LOCAL, next_action="Reduce more stream synchronizations")
        contract = self.contract_hash()
        recommendation = "Compare larger prefill chunks in the long workload."
        review = self.review(
            decision="replan", ids=("sync",), next_action=recommendation,
        )
        self.assertEqual(self.contract_hash(), contract)
        self.assertNotIn(recommendation, json.dumps(self.task("status")))
        pending = self.check("experiment", allowed=False)
        self.assertIn(review["review_id"], json.dumps(pending["issues"]))
        self.apply(review)
        self.check("experiment")
        self.assertEqual(self.contract_hash(), contract)
        self.assertIn(recommendation, json.dumps(self.task("status")))
        self.apply(review, exit_code=2)

    def test_continue_review_allows_precision_diagnosis_and_cannot_finish_stage(self):
        self.initialize()
        self.checkpoint(
            SHORT, LONG, NONDETERMINISM,
            next_action="Isolate repeated 16K output divergence at the first mismatch.",
        )
        review = self.review(ids=("precision",))
        self.apply(review)
        self.check("experiment")
        self.check("phase-change", allowed=False)

    def test_full_phase_and_acceptance_require_matching_explicit_reviews(self):
        self.initialize()
        self.checkpoint(SHORT, LONG, PRECISION)
        self.check("phase-change", allowed=False)
        manual = self.review(ids=("short", "long", "precision"))
        self.apply(manual)
        self.check("phase-change", allowed=False)
        phase_review = self.review(
            "phase-change", ids=("short", "long", "precision"),
        )
        self.check("phase-change", allowed=False)
        self.apply(phase_review)
        self.check("phase-change")
        self.task("advance", "--target", "253")
        self.checkpoint(
            evidence("integration", "pass", "Synthetic integration test passed."),
            stage="reuse",
        )
        self.check("acceptance", allowed=False)
        acceptance = self.review("acceptance", ids=("integration",))
        self.apply(acceptance)
        self.check("acceptance")
        self.task("complete", "--target", "253")
        self.assertEqual(self.task("status")["status"], "completed")
        self.task("check", "--action", "experiment", "--target", "253", exit_code=2)

    def test_bad_review_output_cannot_publish_evidence_or_modify_the_task(self):
        self.initialize()
        self.checkpoint(SHORT)
        contract = self.contract_hash()
        self.review(ids=("unseen-evidence",), status="error", exit_code=2)
        self.assertEqual(self.contract_hash(), contract)
        self.assertEqual(list(self.task_dir.glob("reviews/*.json")), [])

    def test_external_review_requires_explicit_task_permission(self):
        self.initialize()
        self.checkpoint(SHORT)
        result = self.cli(
            REVIEW, "run", "--trigger", "manual",
            "--claude-binary", self.root / "must-not-run.exe",
        )
        self.assertEqual(result["status"], "skipped")
        self.assertIn("disabled", result["reason"])
        self.assertEqual(list(self.task_dir.glob("reviews/*.json")), [])

    def test_manual_review_import_requires_the_snapshot_it_actually_reviewed(self):
        self.initialize()
        self.checkpoint(SHORT)
        keys = ("task_id", "task_revision", "checkpoint_id", "stage")
        original = self.task("status")
        old_result = {
            **{key: original[key] for key in keys},
            "result": {
                "decision": "continue",
                "reason": "Independent human or model reviewed the supplied checkpoint.",
                "evidence": ["short"],
                "next_action": None,
            },
        }
        self.task(
            "update", "--input", self.json_file({"target": "252"}),
            "--expected-revision", "1",
        )
        self.checkpoint(SHORT, expected_revision=2)
        rejected = self.cli(
            REVIEW, "run", "--trigger", "manual",
            "--local-result", self.json_file(old_result), exit_code=2,
        )
        self.assertEqual(rejected["status"], "error")
        self.assertEqual(list(self.task_dir.glob("reviews/*.json")), [])

        current = self.task("status")
        fresh_result = {**old_result, **{key: current[key] for key in keys}}
        accepted = self.cli(
            REVIEW, "run", "--trigger", "manual",
            "--local-result", self.json_file(fresh_result),
        )
        self.assertEqual(accepted["status"], "completed")
        self.assertEqual(accepted["source"], "local")
        self.apply(accepted)
        self.check("experiment", "252")

    def test_in_flight_review_cannot_become_current_after_target_changes(self):
        self.initialize({**TASK, "external_review": True})
        self.checkpoint(SHORT)

        def delayed_review_result(packet, **parameters):
            self.assertNotIn("target", packet["contract"])
            self.task(
                "update", "--input", self.json_file({"target": "252"}),
                "--expected-revision", "1",
            )
            return {
                "decision": "continue",
                "reason": "Result produced from the older packet.",
                "evidence": ["short"],
                "next_action": None,
            }

        arguments = SimpleNamespace(
            trigger="manual", fixture=None, local_result=None, claude_binary=None,
            settings=None, timeout=5, now=None, force=False,
        )
        with patch.object(reviewctl, "review_with_claude", side_effect=delayed_review_result):
            result = reviewctl.run(self.task_dir, arguments, reviewctl.now())
        self.assertEqual(result["status"], "skipped")
        self.assertEqual(result["task_revision"], 2)
        record = self.task_dir / "reviews" / f"{result['review_id']}.json"
        self.assertTrue(json.loads(record.read_text(encoding="utf-8"))["stale_at_write"])
        self.assertEqual(self.cli(REVIEW, "list")["reviews"], [])
        self.apply(result, exit_code=2)
        self.check("experiment", "252")

    def test_early_paused_and_expected_wait_timer_become_due_only_when_appropriate(self):
        self.initialize()
        start = self.created_at()
        early = (start + timedelta(hours=2, minutes=59)).isoformat()
        due = (start + timedelta(hours=3, seconds=1)).isoformat()
        later = (start + timedelta(hours=4, seconds=1)).isoformat()
        self.checkpoint(SHORT, expected_until=(start + timedelta(hours=4)).isoformat())
        self.review("timer", now=early, status="skipped")
        self.review("timer", now=due, status="skipped")
        self.task("pause")
        self.review("timer", now=later, status="skipped")
        self.task("resume")
        self.review("timer", now=later)

    def test_timer_review_deduplicates_and_review_of_old_checkpoint_cannot_apply(self):
        self.initialize()
        start = self.created_at()
        due_time = start + timedelta(hours=3, seconds=1)
        self.checkpoint(SHORT, now=(due_time - timedelta(minutes=1)).isoformat())
        old = self.review("timer", now=due_time.isoformat())
        self.review("timer", now=due_time.isoformat(), status="skipped")
        stale_time = due_time + timedelta(hours=3, seconds=1)
        self.review("timer", now=stale_time.isoformat())
        self.review(
            "timer", now=(stale_time + timedelta(hours=3, seconds=1)).isoformat(),
            status="skipped",
        )
        self.checkpoint(SHORT, LONG, now=stale_time.isoformat())
        self.apply(old, exit_code=2)
        fresh = self.review(ids=("short", "long"), now=stale_time.isoformat())
        self.apply(fresh)


    def test_nondefault_timer_boundaries_slots_and_stall_use_task_interval(self):
        self.initialize({**TASK, "review_interval_minutes": 45})
        start = self.created_at()
        first_due = start + timedelta(minutes=45)
        self.checkpoint(SHORT, now=(first_due - timedelta(minutes=1)).isoformat())

        self.review(
            "timer", now=(first_due - timedelta(seconds=1)).isoformat(),
            status="skipped",
        )
        first = self.review("timer", now=first_due.isoformat())
        self.assertEqual(first["timer_kind"], "progress")
        self.assertEqual(first["timer_slot"], 1)

        updated_at = first_due + timedelta(minutes=1)
        self.checkpoint(SHORT, LONG, now=updated_at.isoformat())
        duplicate = self.review("timer", now=updated_at.isoformat(), status="skipped")
        self.assertIn("slot", duplicate["reason"])

        second_due = first_due + timedelta(minutes=45)
        second = self.review("timer", now=second_due.isoformat())
        self.assertEqual(second["timer_kind"], "progress")
        self.assertEqual(second["timer_slot"], 2)
        stalled = self.review(
            "timer", now=(second_due + timedelta(minutes=45)).isoformat(),
        )
        self.assertEqual(stalled["timer_kind"], "stall")
        self.review(
            "timer", now=(second_due + timedelta(minutes=90)).isoformat(),
            status="skipped",
        )

    def test_changing_only_cadence_keeps_current_stage_and_restarts_review_clock(self):
        self.initialize({**TASK, "review_interval_minutes": 45})
        self.checkpoint(SHORT, LONG, PRECISION)
        self.apply(self.review("phase-change", ids=("short", "long", "precision")))
        self.task("advance", "--target", "253")
        integration = evidence("integration", "pass", "Synthetic integration passed.")
        self.checkpoint(integration, stage="reuse")
        before = self.task("status")

        update = self.json_file({"review_interval_minutes": 90})
        self.task("update", "--input", update, "--expected-revision", "1")
        after = self.task("status")
        self.assertEqual(after["contract"]["review_interval_minutes"], 90)
        for field in ("task_revision", "stage", "stage_index", "checkpoint", "active_since"):
            self.assertEqual(after[field], before[field], field)
        epoch = datetime.fromisoformat(after["review_interval_since"])
        self.assertGreater(epoch, datetime.fromisoformat(before["active_since"]))

        self.task("update", "--input", update, "--expected-revision", "1")
        unchanged = self.task("status")
        self.assertEqual(unchanged["review_interval_since"], after["review_interval_since"])
        changed_due = epoch + timedelta(minutes=90)
        self.review(
            "timer", ids=("integration",),
            now=(changed_due - timedelta(microseconds=1)).isoformat(), status="skipped",
        )
        fired = self.review("timer", ids=("integration",), now=changed_due.isoformat())
        self.assertEqual(fired["timer_slot"], 1)
        self.assertEqual(datetime.fromisoformat(fired["timer_epoch"]), epoch)

    def test_interval_is_an_integer_within_windows_bounds(self):
        for invalid in (0, 44_641, True, 1.5, "90", None):
            with self.subTest(interval=invalid):
                result = self.initialize(
                    {**TASK, "review_interval_minutes": invalid},
                    exit_code=2,
                )
                self.assertEqual(result["status"], "error")
        self.initialize({**TASK, "review_interval_minutes": 1})
        self.assertEqual(self.task("status")["contract"]["review_interval_minutes"], 1)
        self.task(
            "update", "--input", self.json_file({"review_interval_minutes": 44_640}),
            "--expected-revision", "1",
        )
        self.assertEqual(self.task("status")["contract"]["review_interval_minutes"], 44_640)

    def test_legacy_task_state_defaults_to_three_hours(self):
        self.initialize()
        state_path = self.task_dir / "state.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertEqual(state["contract"]["review_interval_minutes"], 180)
        del state["contract"]["review_interval_minutes"]
        state.pop("review_interval_since", None)
        state_path.write_text(json.dumps(state), encoding="utf-8")

        self.assertEqual(self.task("status")["contract"]["review_interval_minutes"], 180)
        due = self.created_at() + timedelta(minutes=180)
        self.checkpoint(SHORT, now=(due - timedelta(minutes=1)).isoformat())
        self.review("timer", now=(due - timedelta(seconds=1)).isoformat(), status="skipped")
        result = self.review("timer", now=due.isoformat())
        self.assertEqual(result["timer_slot"], 1)

if __name__ == "__main__":
    unittest.main(verbosity=2)
