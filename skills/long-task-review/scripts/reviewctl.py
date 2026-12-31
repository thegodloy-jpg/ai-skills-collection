"""Review a published checkpoint using Claude Code routed to DeepSeek."""
from __future__ import annotations

import argparse
import sys
import uuid
from datetime import timedelta
from pathlib import Path

TASK_SCRIPTS = Path(__file__).resolve().parents[2] / "long-task-control" / "scripts"
sys.path.insert(0, str(TASK_SCRIPTS))

from taskctl import (
    TRIGGERS, LockBusy, WorkflowError, current_stage, emit, file_lock, identity,
    matching, load_json, load_state, now, object_fields, review_result, save_state, stamp,
    timestamp, write_json,
)
from claude_review import ClaudeReviewError, review_with_claude

def timer_epoch(state):
    active_since = state["active_since"]
    return max(active_since, state.get("review_interval_since", active_since), key=timestamp)


def skip(reason, state):
    return {"status": "skipped", "reason": reason, **identity(state)}


def timer_state(state, moment):
    checkpoint = state["checkpoint"]
    expected = checkpoint["expected_until"]
    if expected and moment < timestamp(expected):
        return None, None, "waiting for an experiment within its expected runtime"
    minutes = state["contract"]["review_interval_minutes"]
    interval = timedelta(minutes=minutes)
    epoch = timer_epoch(state)
    slot = (moment - timestamp(epoch)) // interval
    if slot < 1:
        return None, None, f"configured review interval ({minutes} minutes) has not elapsed"
    if any(
        record.get("timer_epoch") == epoch and record.get("timer_slot") == slot
        for record in state["reviews"]
    ):
        return None, None, "current review slot already reviewed"

    kind = "progress"
    if moment >= timestamp(checkpoint["recorded_at"]) + interval or expected:
        kind = "stall"
    if any(
        matching(state, record) and (kind == "progress" or record["timer_kind"] == kind)
        for record in state["reviews"]
    ):
        return None, None, "current checkpoint already reviewed for this timer condition"
    return kind, slot, None

def packet_for(state, trigger, timer_kind, moment):
    contract = state["contract"]
    checkpoint = state["checkpoint"]
    # References are local operator pointers. Send only the data in the typed
    # checkpoint fields, never read referenced files or the session transcript.
    evidence = [{
        "id": item["id"], "summary": item["summary"], "result": item["result"],
    } for item in checkpoint["evidence"]]
    return {
        **identity(state), "trigger": trigger, "timer_kind": timer_kind,
        "contract": {
            key: contract[key] for key in
            ("goal", "verification", "constraints", "stop_or_replan")
        },
        "stage_definition": current_stage(state),
        "checkpoint": {
            "summary": checkpoint["summary"], "next_action": checkpoint["next_action"],
            "recorded_at": checkpoint["recorded_at"],
            "expected_until": checkpoint["expected_until"],
        },
        "evidence": evidence, "as_of": stamp(moment),
    }


def run(directory, args, moment):
    state_lock = directory / ".state.lock"
    with file_lock(state_lock):
        state = load_state(directory)
        if state["status"] != "active":
            return skip(f"task is {state['status']}", state)
        if state["checkpoint"] is None:
            return skip("no checkpoint for the active stage", state)
        if moment < timestamp(state["checkpoint"]["recorded_at"]):
            return skip("review time precedes current checkpoint", state)
        timer_kind = timer_slot = None
        if args.trigger == "timer":
            timer_kind, timer_slot, reason = timer_state(state, moment)
            if reason:
                return skip(reason, state)
        if not (args.fixture or args.local_result or state["contract"]["external_review"]):
            return skip("external review is disabled for this task", state)
        if args.trigger in ("phase-change", "acceptance"):
            records = [
                record for record in state["reviews"]
                if record["trigger"] == args.trigger and matching(state, record)
            ]
            if records and not args.force:
                return {
                    "status": "skipped", "reason": "a review exists for this stage gate",
                    **identity(state), "review_id": records[-1]["review_id"],
                }
        packet = packet_for(state, args.trigger, timer_kind, moment)

    if args.fixture:
        value, source = load_json(args.fixture), "fixture"
    elif args.local_result:
        payload = object_fields(load_json(args.local_result), (*identity(state), "result"))
        if any(payload[key] != value for key, value in identity(state).items()):
            raise WorkflowError("local review identity does not match the selected task checkpoint")
        value, source = payload["result"], "local"
    else:
        value, source = review_with_claude(
            packet, claude_binary=args.claude_binary, settings_path=args.settings,
            timeout=args.timeout,
        ), "claude-code-deepseek"
    result = review_result(value, {item["id"] for item in packet["evidence"]})
    review_id = uuid.uuid4().hex
    with file_lock(state_lock):
        updated = load_state(directory)
        meta = {
            **identity(state), "review_id": review_id, "trigger": args.trigger,
            "timer_kind": timer_kind, "timer_slot": timer_slot,
            "timer_epoch": timer_epoch(state) if timer_slot is not None else None,
            "reviewed_at": stamp(moment if args.now else now()),
            "source": source, "decision": result["decision"],
        }
        external_disabled = source == "claude-code-deepseek" and not updated["contract"]["external_review"]
        stale = external_disabled or not matching(updated, packet)
        review_path = directory / "reviews" / f"{review_id}.json"
        review_path.parent.mkdir(exist_ok=True)
        write_json(review_path, {**meta, **result, "stale_at_write": stale})
        if stale:
            return {
                "status": "skipped", "reason": (
                    "external review was disabled during the request" if external_disabled else
                    "checkpoint changed while review was running"
                ),
                **identity(updated), "review_id": review_id,
            }
        updated["reviews"].append(meta)
        save_state(directory, updated, render=False)
    return {"status": "completed", **meta}


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "list"):
        command = commands.add_parser(name)
        command.add_argument("--task-dir", type=Path, required=True)
        if name == "list":
            continue
        command.add_argument("--trigger", choices=TRIGGERS, default="manual")
        command.add_argument("--now", help="ISO 8601 timestamp override for controlled replay")
        command.add_argument("--timeout", type=float, default=90)
        command.add_argument("--claude-binary")
        command.add_argument("--settings", help="optional Claude user settings for the review process")
        command.add_argument("--force", action="store_true", help="re-review an existing stage gate")
        sources = command.add_mutually_exclusive_group()
        sources.add_argument("--fixture", type=Path, help="synthetic reviewer output for tests")
        sources.add_argument("--local-result", type=Path, help="manual independent review result JSON")
    return parser.parse_args()


def main():
    args = parse_args()
    directory = args.task_dir.resolve()
    try:
        if not (directory / "state.json").is_file():
            raise WorkflowError("task directory is not initialized")
        if args.command == "list":
            with file_lock(directory / ".state.lock"):
                state = load_state(directory)
            applied = {entry["review_id"] for entry in state["receipts"]}
            emit({
                **identity(state), "status": state["status"], "reviews": [
                    {
                        **record, "current": matching(state, record),
                        "applied": record["review_id"] in applied,
                    } for record in state["reviews"]
                ],
            })
            return 0
        if not 1 <= args.timeout <= 120:
            raise WorkflowError("review timeout must be between 1 and 120 seconds")
        if args.force and args.trigger == "timer":
            raise WorkflowError("timer reviews must follow the timer interval and deduplication")
        with file_lock(directory / ".review.lock", wait=0):
            result = run(directory, args, timestamp(args.now) if args.now else now())
        emit(result)
        return 0
    except LockBusy as error:
        emit({"status": "busy", "reason": str(error)})
        return 0
    except (WorkflowError, ClaudeReviewError, OSError) as error:
        emit({"status": "error", "reason": str(error)})
        return 2


if __name__ == "__main__":
    sys.exit(main())
