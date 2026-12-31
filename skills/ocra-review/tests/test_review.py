"""Offline routing, guardrail and report-reconciliation checks. No model calls."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import review
import methods


def route(files, kind="auto", manual=None):
    return methods.route(dict(target="WORKTREE", _after={p: t.encode() for p, t in files.items()}), kind, manual)


class Routing(unittest.TestCase):
    def test_capability_synonyms_keep_the_same_checks(self):
        for forms in (("当前提供单节点部署。", "当前支持单节点部署。"),
                      ("This version provides an API.", "This version supports an API.")):
            first, second = (route({"answer.md": s}, "answer") for s in forms)
            self.assertEqual(first, second)
            self.assertEqual(first["selected"], ["evidence"])

    def test_examples_and_names_do_not_escalate(self):
        cases = ["支持，回退，方案，性能。", "P95 is a percentile.", "> 吞吐提升 30%",
                 "参照 [说明](https://example.org/throughput/95%)", "\x60提升30%\x60",
                 "~~~\n# 方案\n延迟 80ms\n~~~", "准确率取决于测试集。\n进度为 30%。"]
        for s in cases:
            with self.subTest(s=s):
                self.assertEqual(route({"proposal-analysis-plan.md": s}, "answer")["selected"], ["evidence"])

    def test_comparison_and_design_trigger_scenarios(self):
        for s in ["实测吞吐提升 95%。", "Latency was 1.5ms", "# 调优方案\n检查接口", "## Architecture"]:
            self.assertEqual(route({"a.md": s}, "answer")["selected"], ["evidence", "scenario"])

    def test_agent_intent_works_without_keywords(self):
        data = dict(target="ARTIFACT", _after={"a.md": b"Choose A first, then B."})
        for focus in ("analysis", "design"):
            result = methods.route(data, "answer", focus=focus)
            self.assertEqual(result["focus"], focus)
            self.assertIn("scenario", result["selected"])
        with self.assertRaises(ValueError):
            methods.route(data, "document", focus="analysis")

    def test_explicit_requests_override_scores(self):
        r = route({"a.md": "吞吐提升 10%"}, "answer", ["evidence"])
        self.assertIn("scenario", r["recommended"])
        self.assertEqual(r["overridden"], ["scenario"])
        self.assertEqual(r["selected"], ["evidence"])

    def test_partial_task_is_not_a_finished_reviewer(self):
        first = dict(taskId="1", reviewer="security", files=["x.py"])
        second = dict(taskId="2", reviewer="security", files=["y.py"])
        scope = methods.reconcile([first, second], [dict(first, status="completed")])
        self.assertEqual(scope["completed"], [])
        self.assertEqual(scope["completedTasks"], 1)
        self.assertEqual(len(scope["missingTasks"]), 1)

    def test_planning_never_claims_completion(self):
        plan = dict(tasks=[dict(taskId="1", reviewer="correctness", files=["x.py"])])
        scope = methods.inventory(plan, ["correctness"])
        self.assertIn("performance", scope["notRequested"])
        self.assertIn("security", scope["notRequested"])
        self.assertEqual(scope["scheduled"], ["correctness"])
        self.assertEqual(scope["completed"], [])

    def test_local_destinations_and_public_citations(self):
        source = (r"[a](C:\dev\src(test)\test.md) [b](file:///home/demo/a) " +
                  "[c](codex://threads/test) [d](https://example.org/public)\n[e](<F:/a b.md>)")
        masked, count = methods.mask_destinations(source.encode())
        self.assertEqual(count, 4)
        self.assertEqual(masked.decode(), "[a](urn:ocra:local:1) [b](urn:ocra:local:2) " +
                         "[c](urn:ocra:local:3) [d](https://example.org/public)\n[e](urn:ocra:local:4)")
        self.assertEqual(methods.mask_destinations(b"[bad]()"), (b"[bad]()", 0))
        with self.assertRaises(ValueError):
            methods.mask_destinations(b"[bad](C:/private\nnext line")

    def test_code_and_context(self):
        self.assertEqual(route({"x.py": "# design added 20%"})["selected"], ["correctness"])

    def test_design(self):
        self.assertEqual(route({"idea.md": "架构设计和回退"})["selected"], ["evidence", "scenario"])

    def test_answer(self):
        self.assertEqual(route({"a.txt": "Which field?"}, "answer")["selected"], ["evidence"])

    def test_analysis(self):
        self.assertEqual(route({"a.md": "Observed throughput +30%"})["selected"], ["evidence", "scenario"])

    def test_mixed(self):
        self.assertEqual(route({"a.md": "测试方案", "x.py": "x=1"})["selected"],
                         ["correctness", "evidence", "scenario"])

    def test_explicit_selection(self):
        self.assertEqual(route({"a.md": "proposal"}, manual=["docs"])["selected"], ["docs"])

    def test_invalid_kind(self):
        with self.assertRaises(ValueError):
            route({"x.py": "x=1"}, "answer")

    def test_partial_plan_coverage(self):
        jobs = [dict(reviewer="evidence", files=["a.md"]),
                dict(reviewer="correctness", files=["a.md", "b.md", "x.py"])]
        missing = methods.coverage_gaps(jobs, ["evidence", "correctness"], ["a.md", "b.md", "x.py"])
        self.assertEqual(missing, {"evidence": ["b.md"]})

    def test_empty_scope(self):
        self.assertEqual(route({}, "answer")["selected"], [])

    def test_duplicate_and_wrong_coverage(self):
        job = dict(taskId="a", reviewer="docs", files=["a.md"])
        done = dict(job, status="completed")
        for extra in [done, dict(done, files=["changed.md"]), dict(done, reviewer="other")]:
            self.assertTrue(methods.reconcile([job], [done, extra])["unexpectedTasks"])
        self.assertTrue(methods.reconcile([job], [dict(done, ended="step_cap")])["missingTasks"])


class Artifact(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "input"
        self.root.mkdir()
        (self.root / "a.md").write_text("Current limit is 8.\n", encoding="utf8")
        (self.root / "ref.py").write_text("LIMIT = 8\n", encoding="utf8")
        self.args = SimpleNamespace(repo=self.root, artifact="a.md", context=["ref.py"], file=[],
            kind="design", action="plan", rules=None, reviewer=None, commit=None, expect=None)
        self.jobs = [dict(taskId=r + "-1", reviewer=r, files=["a.md"]) for r in methods.EXTRA]
        self.plan = dict(tasks=self.jobs, selected=["a.md"], excluded=[], warnings=[], skipped=[], promptTokens=50)
        self.item = dict(quote="limit is 8", source="ref.py", excerpt="LIMIT = 8",
                         basis="source", status="supported", reason="matches the reference")
        self.calls = 0

    def run_review(self, omit=False, no_record=False):
        def fake(repo, out, reviewers, plan, model=None):
            if plan:
                return 0, self.plan, 0.1
            self.calls += 1
            if not no_record:
                row = dict(file="a.md", items=[self.item])
                (out / "claims.jsonl").write_text(json.dumps(row) + "\n", encoding="utf8")
            return 0, dict(tasks=[dict(t, status="completed") for t in self.jobs[int(omit):]],
                coverage=[dict(path="a.md", status="reviewed")], findings=[], verdict="approved"), 1
        with patch.object(review, "run_ocra", side_effect=fake), patch.object(review, "probe", return_value={}), \
                patch.object(review, "current_model", return_value="offline-test"):
            for action in ["plan", "review"]:
                self.args.action = action
                out = self.base / action
                out.mkdir()
                res = dict(complete=False)
                rc = review.execute(self.args, out, res)
                self.args.expect = res["digest"]
            return rc, res

    def test_valid_ledger(self):
        code, res = self.run_review()
        self.assertEqual((code, res["status"], res["claims"]["items"][0]["sourceLine"]), (0, "clear", 1))
        self.assertEqual(self.calls, 1)
        self.assertIn(res["skillBuild"]["origin"], ("working_copy", "installed"))
        self.assertEqual(res["limits"]["maxConcurrentTasks"], 2)
        self.assertEqual(res["reviewerCoverage"]["completedTasks"], 2)

    def test_masked_link_still_binds_original(self):
        def capture(path):
            (self.root / "a.md").write_text(f"[source]({path})", encoding="utf8")
            return methods.collect_artifact(self.root, "a.md", [])
        a, b = capture("F:/one.md"), capture("F:/two.md")
        self.assertEqual(a["_after"], b["_after"])
        self.assertNotEqual(a["digest"], b["digest"])
        self.assertEqual(a["maskedLocalLinks"], 1)

    def test_planning_budget_does_not_promise_execution(self):
        self.plan["promptTokens"] = review.BUDGET + 1
        code, res = self.run_review()
        self.assertEqual((code, res["status"], self.calls), (3, "not_started", 0))
        self.assertEqual(res["reviewerCoverage"]["completed"], [])

    def test_missing_job_same_file(self):
        code, res = self.run_review(omit=True)
        self.assertEqual((code, res["complete"], res["status"]), (3, False, "incomplete"))
        self.assertNotIn("verdict", res)

    def test_unscheduled_reviewer(self):
        self.plan.update(tasks=self.jobs[:1], skipped=[dict(reviewer="evidence", reason="below_tier", bundle="a.md")])
        code, res = self.run_review()
        self.assertEqual((code, res["eligible"], self.calls), (3, False, 0))
        self.assertIn("reviewer_not_scheduled", res["blockers"])

    def test_missing_claims(self):
        code, res = self.run_review(no_record=True)
        self.assertEqual((code, res["claims"]["missingFiles"]), (3, ["a.md"]))

    def test_unresolved(self):
        self.item = dict(quote="limit is 8", status="unresolved", basis="assumption", reason="unknown")
        code, res = self.run_review()
        self.assertEqual((code, res["verdict"], res["status"]), (0, "needs_evidence", "needs_evidence"))

    def test_conflict_even_if_engine_approved(self):
        self.item.update(status="contradicted")
        code, res = self.run_review()
        self.assertEqual((res["ocraVerdict"], res["verdict"]), ("approved", "contradicted"))

    def test_bad_citation(self):
        self.item.update(excerpt="LIMIT = 9")
        self.assertEqual(self.run_review()[0], 3)

    def test_circular_citation(self):
        self.item.update(source="a.md", excerpt="limit is 8")
        self.assertEqual(self.run_review()[0], 3)

    def test_reject_assumptions_as_facts(self):
        self.item.update(basis="assumption")
        self.assertEqual(self.run_review()[0], 3)

    def test_no_context_input(self):
        self.args.context = []
        self.assertEqual(self.run_review()[0], 3)

    def test_context_bound(self):
        get = lambda: methods.collect_artifact(self.root, "a.md", ["ref.py"])
        first = get()
        (self.root / "ref.py").write_text("LIMIT = 5\n", encoding="utf8")
        self.assertNotEqual(first["digest"], get()["digest"])
        self.assertEqual(first["selected"], ["a.md"])

    def test_block_unsafe_inputs(self):
        (self.root / "leak.md").write_text("password='simulated-value'", encoding="utf8")
        for name in ["leak.md", "../a.md", ".agents/a.md", "ref.py", "C:/not-here.md"]:
            with self.assertRaises(ValueError, msg=name):
                methods.collect_artifact(self.root, name, [])
        with self.assertRaises(ValueError):
            methods.collect_artifact(self.root, "a.md", ["a.md"])


if __name__ == "__main__":
    unittest.main()
