"""Durable task state shared by the two long-task skills."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


class WorkflowError(Exception):
    """An input or state error the caller can correct."""


class LockBusy(WorkflowError):
    pass


IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")
DECISIONS = ("continue", "replan", "need_evidence")
ACTIONS = ("experiment", "phase-change", "acceptance")
TRIGGERS = ("manual", "timer", "phase-change", "acceptance")


def now():
    return datetime.now(timezone.utc)


def stamp(value=None):
    return (value or now()).isoformat(timespec="microseconds")


def timestamp(value):
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.utcoffset() is not None:
            return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        pass
    raise WorkflowError("expected an ISO 8601 time with a timezone offset")


def identifier(value, label):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise WorkflowError(f"{label} must be a simple identifier")
    return value


def nonempty(value, label, maximum=4000):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise WorkflowError(f"{label} must be nonblank text of at most {maximum} characters")
    return value.strip()


def object_fields(value, required, optional=()):
    if not isinstance(value, dict):
        raise WorkflowError("expected a JSON object")
    missing = sorted(set(required) - value.keys())
    unknown = sorted(value.keys() - set(required) - set(optional))
    if missing or unknown:
        raise WorkflowError(f"invalid fields; missing={missing}, unknown={unknown}")
    return value


def list_of(value, label, limit):
    if not isinstance(value, list) or len(value) > limit:
        raise WorkflowError(f"{label} must be a list of at most {limit} entries")
    return value


def unique(values, label):
    if len(values) != len(set(values)):
        raise WorkflowError(f"{label} must be unique")


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise WorkflowError(f"cannot read valid JSON from {Path(path).name}") from error


def atomic_write(path, content):
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
    ) as handle:
        pending = Path(handle.name)
        try:
            handle.write(content)
            handle.close()
            os.replace(pending, path)
        finally:
            pending.unlink(missing_ok=True)


def write_json(path, data):
    atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


@contextmanager
def file_lock(path, wait=8):
    with path.open("a+b") as handle:
        deadline = time.monotonic() + wait
        while True:
            handle.seek(0)
            try:
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as error:
                if time.monotonic() >= deadline:
                    raise LockBusy(f"{path.name} is busy") from error
                time.sleep(0.08)
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


CONTRACT_FIELDS = ("task_id", "goal", "verification", "constraints", "stop_or_replan", "stages")
CONTRACT_OPTIONS = ("target", "external_review", "review_interval_minutes")
DEFAULT_REVIEW_INTERVAL_MINUTES = 180
# Windows Task Scheduler supports repetition intervals from 1 minute to 31 days.
MAX_REVIEW_INTERVAL_MINUTES = 31 * 24 * 60


def review_interval_minutes(contract):
    value = contract.get("review_interval_minutes", DEFAULT_REVIEW_INTERVAL_MINUTES)
    if type(value) is not int or not 1 <= value <= MAX_REVIEW_INTERVAL_MINUTES:
        raise WorkflowError(
            f"review_interval_minutes must be an integer from 1 to {MAX_REVIEW_INTERVAL_MINUTES}"
        )
    return value


def validate_contract(data):
    object_fields(data, CONTRACT_FIELDS, CONTRACT_OPTIONS)
    task_id = identifier(data["task_id"], "task_id")
    stages = []
    for stage in list_of(data["stages"], "stages", 20):
        object_fields(stage, ("id", "outcome", "required_evidence"))
        evidence = [
            identifier(value, "required evidence ID")
            for value in list_of(stage["required_evidence"], "required_evidence", 30)
        ]
        if not evidence:
            raise WorkflowError("each stage must declare at least one required evidence ID")
        unique(evidence, "required evidence IDs in a stage")
        stages.append({
            "id": identifier(stage["id"], "stage ID"),
            "outcome": nonempty(stage["outcome"], "stage outcome"),
            "required_evidence": evidence,
        })
    if not stages:
        raise WorkflowError("at least one stage is required")
    unique([stage["id"] for stage in stages], "stage IDs")
    external_review = data.get("external_review", False)
    if not isinstance(external_review, bool):
        raise WorkflowError("external_review must be true or false")
    target = data.get("target")
    return {
        "task_id": task_id,
        "goal": nonempty(data["goal"], "goal"),
        "target": nonempty(target, "target", 250) if target is not None else None,
        "verification": nonempty(data["verification"], "verification"),
        "constraints": [
            nonempty(value, "constraint", 1200)
            for value in list_of(data["constraints"], "constraints", 20)
        ],
        "stop_or_replan": nonempty(data["stop_or_replan"], "stop_or_replan"),
        "stages": stages,
        "external_review": external_review,
        "review_interval_minutes": review_interval_minutes(data),
    }


def current_stage(state):
    return state["contract"]["stages"][state["stage_index"]]


def validate_checkpoint(data, state):
    object_fields(data, ("stage", "summary", "next_action", "evidence"), ("expected_until",))
    if data["stage"] != current_stage(state)["id"]:
        raise WorkflowError("checkpoint stage does not match the active stage")
    evidence = []
    for item in list_of(data["evidence"], "evidence", 30):
        object_fields(item, ("id", "summary", "result"), ("reference",))
        if item["result"] not in ("pass", "fail", "pending"):
            raise WorkflowError("evidence result must be pass, fail, or pending")
        record = {
            "id": identifier(item["id"], "evidence ID"),
            "summary": nonempty(item["summary"], "evidence summary", 1500),
            "result": item["result"],
        }
        if "reference" in item:
            record["reference"] = nonempty(item["reference"], "evidence reference", 2000)
        evidence.append(record)
    unique([item["id"] for item in evidence], "checkpoint evidence IDs")
    expected = data.get("expected_until")
    return {
        "stage": data["stage"],
        "summary": nonempty(data["summary"], "checkpoint summary"),
        "next_action": nonempty(data["next_action"], "next action", 2000),
        "evidence": evidence,
        "expected_until": stamp(timestamp(expected)) if expected is not None else None,
    }


def review_result(data, evidence_ids):
    object_fields(data, ("decision", "reason", "evidence", "next_action"))
    if data["decision"] not in DECISIONS:
        raise WorkflowError("invalid review decision")
    ids = [
        identifier(value, "review evidence ID")
        for value in list_of(data["evidence"], "review evidence", 30)
    ]
    unique(ids, "review evidence IDs")
    if any(value not in evidence_ids for value in ids):
        raise WorkflowError("review refers to evidence outside its checkpoint")
    action = data["next_action"]
    if data["decision"] == "replan" and (action is None or not ids):
        raise WorkflowError("a replan review must cite evidence and propose a next action")
    return {
        "decision": data["decision"],
        "reason": nonempty(data["reason"], "review reason", 1500),
        "evidence": ids,
        "next_action": nonempty(action, "review next action", 2000) if action is not None else None,
    }


def load_state(directory):
    state = load_json(directory / "state.json")
    if not isinstance(state, dict) or state.get("schema_version") != 1:
        raise WorkflowError("unsupported or invalid task state")
    contract = state.get("contract")
    if not isinstance(contract, dict):
        raise WorkflowError("invalid task contract in state")
    contract["review_interval_minutes"] = review_interval_minutes(contract)
    return state


def identity(state):
    checkpoint = state["checkpoint"]
    return {
        "task_id": state["contract"]["task_id"],
        "task_revision": state["task_revision"],
        "checkpoint_id": checkpoint["id"] if checkpoint else None,
        "stage": current_stage(state)["id"],
    }


def matching(state, record):
    return state["status"] == "active" and all(
        record.get(key) == value for key, value in identity(state).items()
    )


def render_views(directory, state):
    contract = state["contract"]
    task = [
        f"# {contract['task_id']}",
        f"Task revision {state['task_revision']} · {state['status']}",
        "本文件由 taskctl 生成。以 state.json 及 taskctl 更新为准。",
        "## 目标", contract["goal"],
        "## 验证", contract["verification"],
        "## 运行边界", f"- 目标环境 {contract['target'] or '未限定'}",
        *[f"- {value}" for value in contract["constraints"]],
        f"- 定时巡检间隔 {contract['review_interval_minutes']} 分钟",
        f"- 外部审查 {'启用' if contract['external_review'] else '关闭'}",
        "## 转向或停止", contract["stop_or_replan"], "## 阶段",
    ]
    for stage in contract["stages"]:
        task.extend([
            f"### {stage['id']}", stage["outcome"],
            "- 必测证据 " + ", ".join(stage["required_evidence"]),
        ])
    progress = [
        "# 当前进展", f"任务版本 {state['task_revision']} · 阶段 {current_stage(state)['id']}",
        "本文件由 taskctl 生成。通过 checkpoint 或 apply-review 更新。",
    ]
    checkpoint = state["checkpoint"]
    if checkpoint:
        progress.extend([
            f"## 检查点 {checkpoint['id']}", checkpoint["summary"],
            "## 下一步", checkpoint["next_action"], "## 证据",
        ])
        if checkpoint["expected_until"]:
            progress.append(f"预计等待至 {checkpoint['expected_until']}")
        for item in checkpoint["evidence"]:
            progress.append(f"- {item['id']} [{item['result']}] {item['summary']}")
            if item.get("reference"):
                progress.append(f"  - {item['reference']}")
    else:
        progress.append("当前阶段尚未发布检查点。")
    if state["receipts"]:
        receipt = state["receipts"][-1]
        progress.extend([
            "## 最近处理的审查",
            f"- {receipt['review_id']} [{receipt['disposition']}] {receipt['reason']}",
        ])
    atomic_write(directory / "TASK.md", "\n\n".join(task) + "\n")
    atomic_write(directory / "PROGRESS.md", "\n\n".join(progress) + "\n")


def save_state(directory, state, render=True):
    write_json(directory / "state.json", state)
    if render:
        render_views(directory, state)


def add_checkpoint(state, data, moment=None):
    state["checkpoint_seq"] += 1
    state["checkpoint"] = {
        **data, "id": state["checkpoint_seq"], "recorded_at": stamp(moment),
    }


def gate_issues(state, action, target):
    if state["status"] != "active":
        return [f"task is {state['status']}"]
    expected = state["contract"]["target"]
    if expected is not None and target != expected:
        return [f"actual target {target!r} does not match authorized target {expected!r}"]
    applied = {receipt["review_id"] for receipt in state["receipts"]}
    pending = [
        record["review_id"] for record in state["reviews"]
        if record["decision"] != "continue" and matching(state, record)
        and record["review_id"] not in applied
    ]
    if pending:
        return ["handle the current review before the next action: " + ", ".join(pending)]
    if action == "experiment":
        return []
    checkpoint = state["checkpoint"]
    if checkpoint is None:
        return ["no checkpoint for the active stage"]
    last_stage = state["stage_index"] == len(state["contract"]["stages"]) - 1
    if action == "phase-change" and last_stage:
        return ["the current stage is final; use acceptance"]
    if action == "acceptance" and not last_stage:
        return ["earlier stages must be closed before final acceptance"]
    passed = {
        item["id"] for item in checkpoint["evidence"] if item["result"] == "pass"
    }
    missing = [key for key in current_stage(state)["required_evidence"] if key not in passed]
    if missing:
        return ["missing passing evidence: " + ", ".join(missing)]
    checklist = [
        record for record in state["reviews"]
        if matching(state, record) and record["trigger"] == action
    ]
    if checklist:
        latest = checklist[-1]
        if latest["decision"] == "continue" and any(
            receipt["review_id"] == latest["review_id"] and receipt["disposition"] == "accept"
            for receipt in state["receipts"]
        ):
            return []
    return [f"latest matching {action} review must return continue and be accepted"]


def apply_review(directory, state, args):
    key = identifier(args.review_id, "review_id")
    if any(item["review_id"] == key for item in state["receipts"]):
        raise WorkflowError("review already applied")
    if not any(item["review_id"] == key for item in state["reviews"]):
        raise WorkflowError("review is not registered for this task")
    review = load_json(directory / "reviews" / f"{key}.json")
    if review["review_id"] != key or not matching(state, review):
        raise WorkflowError("review is stale or belongs to another checkpoint")
    reason = nonempty(args.reason, "disposition reason", 1500)
    if args.next_action and args.disposition != "partial":
        raise WorkflowError("--next-action is used with partial adoption")
    if args.disposition == "partial" and not args.next_action:
        raise WorkflowError("partial adoption requires --next-action")
    next_action = args.next_action
    if args.disposition == "accept" and review["decision"] != "continue":
        next_action = review["next_action"]
    state["receipts"].append({
        **identity(state), "review_id": key,
        "disposition": args.disposition, "reason": reason, "at": stamp(),
    })
    checkpoint = state["checkpoint"]
    if next_action and next_action != checkpoint["next_action"]:
        add_checkpoint(state, {
            **checkpoint, "next_action": nonempty(next_action, "next action", 2000),
            "expected_until": None,
        })


def response(state, status=None):
    return {**identity(state), "status": status or state["status"]}


def dispatch(directory, args):
    action = args.command
    if action == "init":
        contract = validate_contract(load_json(args.input))
        if any((directory / name).exists() for name in ("state.json", "TASK.md", "PROGRESS.md", "reviews")):
            raise WorkflowError("task already initialized in this directory")
        created_at = stamp()
        state = {
            "schema_version": 1, "task_revision": 1, "contract": contract,
            "stage_index": 0, "checkpoint_seq": 0, "checkpoint": None,
            "status": "active", "created_at": created_at, "active_since": created_at,
            "reviews": [], "receipts": [],
        }
        save_state(directory, state)
        return response(state), 0

    state = load_state(directory)
    if action == "status":
        return {**state, **identity(state)}, 0
    if action == "render":
        render_views(directory, state)
        return response(state), 0
    if state["status"] == "completed":
        raise WorkflowError("task is already completed")
    if action in ("check", "advance", "complete"):
        gate = args.action if action == "check" else (
            "phase-change" if action == "advance" else "acceptance"
        )
        issues = gate_issues(state, gate, args.target)
        if args.expected_revision is not None and args.expected_revision != state["task_revision"]:
            issues.append("expected revision does not match the latest task revision")
        if issues:
            return {**response(state, "denied"), "issues": issues}, 2
        if action == "check":
            return response(state, "allowed"), 0
        if action == "advance":
            state["stage_index"] += 1
            state["checkpoint"] = None
        else:
            state["status"] = "completed"
    elif action == "update":
        if args.expected_revision != state["task_revision"]:
            raise WorkflowError("expected revision does not match the latest task revision")
        patch = object_fields(load_json(args.input), (), CONTRACT_FIELDS[1:] + CONTRACT_OPTIONS)
        previous = state["contract"]
        contract = validate_contract({**previous, **patch})
        if contract == previous:
            return response(state), 0
        changed_at = stamp()
        state["contract"] = contract
        if contract["review_interval_minutes"] != previous["review_interval_minutes"]:
            state["review_interval_since"] = changed_at
        review_policy = {"external_review", "review_interval_minutes"}
        if any(contract[key] != previous[key] for key in contract.keys() - review_policy):
            state["task_revision"] += 1
            state["stage_index"] = 0
            state["checkpoint"] = None
            state["active_since"] = changed_at
    elif action == "checkpoint":
        if state["status"] != "active":
            raise WorkflowError("only an active task can publish a checkpoint")
        data = validate_checkpoint(load_json(args.input), state)
        if args.expected_revision != state["task_revision"]:
            raise WorkflowError("expected revision does not match the latest task revision")
        current = state["checkpoint"]
        if current and all(current[key] == value for key, value in data.items()):
            return response(state), 0
        add_checkpoint(state, data, timestamp(args.now) if args.now else None)
    elif action == "apply-review":
        apply_review(directory, state, args)
    elif action == "pause":
        state["status"] = "paused"
    elif action == "resume":
        if state["status"] == "paused":
            state["status"] = "active"
            state["active_since"] = stamp()
            if state["checkpoint"]:
                add_checkpoint(state, state["checkpoint"])
    save_state(directory, state)
    return response(state), 0


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("init", "update", "checkpoint", "check", "advance", "complete",
                 "apply-review", "status", "render", "pause", "resume"):
        command = commands.add_parser(name)
        command.add_argument("--task-dir", type=Path, required=True)
        if name in ("init", "update", "checkpoint"):
            command.add_argument("--input", type=Path, required=True)
        if name in ("update", "checkpoint"):
            command.add_argument("--expected-revision", type=int, required=True)
        if name == "checkpoint":
            command.add_argument("--now", help="ISO 8601 timestamp override for controlled replay")
        if name in ("check", "advance", "complete"):
            command.add_argument("--expected-revision", type=int)
            command.add_argument("--target")
        if name == "check":
            command.add_argument("--action", choices=ACTIONS, required=True)
        if name == "apply-review":
            command.add_argument("--review-id", required=True)
            command.add_argument("--disposition", choices=("accept", "partial", "decline"), required=True)
            command.add_argument("--reason", required=True)
            command.add_argument("--next-action")
    return parser.parse_args()


def emit(data):
    print(json.dumps(data, ensure_ascii=True))


def main():
    args = parse_args()
    directory = args.task_dir.resolve()
    try:
        if args.command == "init":
            directory.mkdir(parents=True, exist_ok=True)
        elif not (directory / "state.json").is_file():
            raise WorkflowError("task directory is not initialized")
        with file_lock(directory / ".state.lock"):
            output, code = dispatch(directory, args)
        emit(output)
        return code
    except (WorkflowError, OSError) as error:
        emit({"status": "error", "reason": str(error)})
        return 2


if __name__ == "__main__":
    sys.exit(main())
