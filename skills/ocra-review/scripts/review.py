"""Run a pinned, read-only Ocra review of an isolated selection. Python 3.12."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from snapshot import collect, materialize
import methods

VERSION = "0.32.1"
PREFIX = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Ocra" / VERSION
CLI = PREFIX / "node_modules/@open-cr-agent/cli/dist/main.js"
NATIVE = PREFIX / "node_modules/@openai/codex-win32-x64/vendor/x86_64-pc-windows-msvc/bin/codex.exe"
NODE = Path(os.environ.get("OCRA_NODE") or (Path(os.environ["ProgramFiles"]) / "nodejs" / "node.exe"))
if not NODE.is_absolute():
    raise ValueError("Set OCRA_NODE to the absolute path of a trusted Node.js executable.")
BUDGET = 32000
TASKS = 4
CONFIG = {
    "runtime": "codex",
    "models": dict.fromkeys(("standard", "light", "top"), "codex/default"),
    "concurrency": 2, "taskTimeoutMinutes": 5, "runTimeoutMinutes": 12,
    "maxTasks": TASKS, "verify": True, "judge": True, "ultra": False,
    "fixes": False, "linkedTasks": False, "plugins": [],
}


def build_info():
    """Bind the plan to the actual wrapper and mark where verification ran."""
    installed = Path.home() / ".codex" / "skills" / "ocra-review"
    origin = "installed" if HERE.parent == installed.resolve() else "working_copy"
    files = ("methods.py", "review.py", "reviewers.mjs", "runtime.mjs", "snapshot.py")
    hashes = {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in files}
    fingerprint = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    return dict(origin=origin, sha256=fingerprint)


def current_model():
    home = Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")
    models = json.loads((home / "models_cache.json").read_bytes())["models"]
    return min((m for m in models if m.get("visibility") == "list"), key=lambda m:m["priority"])["slug"]


def environment():
    names = set(("SYSTEMROOT WINDIR PATH PATHEXT HOME USERPROFILE CODEX_HOME APPDATA LOCALAPPDATA "
                 "TEMP TMP COMSPEC SYSTEMDRIVE PROGRAMFILES PROGRAMFILES(X86) LANG LC_ALL LC_CTYPE "
                 "HTTP_PROXY HTTPS_PROXY NO_PROXY SSL_CERT_FILE SSL_CERT_DIR").split())
    env = {k:v for k,v in os.environ.items() if k.upper() in names}
    env.update(OCRA_CLOUD="off", OCRA_CODEX_BIN=str(NATIVE), GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    env["NO_PROXY"] = "localhost,127.0.0.1,::1," + env.get("NO_PROXY", "")
    return env


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def probe(live):
    env = environment()
    def run(*cmd):
        p = subprocess.run(cmd, cwd=PREFIX, env=env, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=30)
        if p.returncode:
            raise RuntimeError(f"Runtime check failed: {Path(cmd[0]).name} {cmd[1:]}")
        return p.stdout.decode("utf-8", "replace").strip()

    node = run(NODE, "--version")
    if run(NODE, CLI, "--version") != VERSION:
        raise RuntimeError("Unexpected Ocra version")
    result = {"ocra": VERSION, "node": node, "cloud": "off", "runtime": "codex"}
    if live:
        result["model"] = current_model()
        if not (PREFIX / "node_modules/@modelcontextprotocol/sdk/package.json").is_file():
            raise RuntimeError("MCP SDK is missing")
        result["native"] = run(NATIVE, "--version")
        if result["native"] != "codex-cli 0.180.0":
            raise RuntimeError("The isolated Codex version changed")
        flags = {s.split()[0] for s in run(NATIVE, "features", "list").splitlines() if s.strip()}
        if not {"shell_tool", "unified_exec"}.issubset(flags):
            raise RuntimeError("Codex cannot disable execution tools")
        run(NATIVE, "login", "status")
        result["signedIn"] = True
    return result


def run_ocra(repo, out, reviewers, plan, model=None):
    name = "plan" if plan else "report"
    env = environment()
    cmd = [NODE, CLI, "review"] if plan else [NODE, HERE/"runtime.mjs"]
    if model:
        env["OCRA_REVIEW_MODEL"] = model
    cmd += ["--config", out/"config.json", "--no-ultra", "--format", "json",
           "--reviewers", ",".join(reviewers)]
    if plan:
        cmd.append("--plan")
    started = time.monotonic()
    with (out / (name+".json")).open("xb") as stdout, (out / (name+".log")).open("xb") as stderr:
        child = subprocess.Popen(cmd, cwd=repo, env=env, stdin=subprocess.DEVNULL,
                                 stdout=stdout, stderr=stderr, creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            code = child.wait(timeout=120 if plan else 800)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            if child.poll() is None:
                subprocess.run([Path(os.environ["SYSTEMROOT"])/"System32/taskkill.exe",
                                "/PID", str(child.pid), "/T", "/F"], capture_output=True, timeout=20)
                child.wait(timeout=10)
            raise
    seconds = round(time.monotonic() - started, 2)
    (out / (name + ".exit")).write_text(str(code), encoding="ascii")
    try:
        data = json.loads((out / (name+".json")).read_bytes())
    except ValueError as exc:
        raise RuntimeError(f"Ocra did not return JSON (exit {code}). Check {name}.log") from exc
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("Unsupported Ocra output schema")
    return code, data, seconds


def classify(report, code, expected):
    """Never trust the verdict alone. Even total failures can say 'approved'."""
    tasks = report.get("tasks", [])
    coverage = report.get("coverage", [])
    reviewed = {c["path"] for c in coverage if c["status"] == "reviewed"}
    gaps = sorted(set(expected) - reviewed)
    if code == 130:
        return "interrupted", gaps, 130
    if code not in (0, 1, 3) or not any(t["status"] == "completed" for t in tasks):
        return "failed", gaps, 2
    if (not expected or code == 3 or gaps or any(c["status"] != "reviewed" for c in coverage)
            or any(t["status"] != "completed" or t.get("ended") for t in tasks)
            or report.get("unverifiedCriticals", 0)):
        return "incomplete", gaps, 3
    if not isinstance(report.get("findings"), list) or report.get("verdict") not in {
            "approved", "approved_with_comments", "minor_issues", "significant_concerns"}:
        return "failed", gaps, 2
    if code == 1 or report["verdict"] == "significant_concerns":
        return "concerns", gaps, 1
    return ("findings" if report["findings"] else "clear"), gaps, 0


def custom_rules(path):
    if not path:
        return None
    if path.name != "rules.json" or path.is_symlink() or path.stat().st_size > 20000:
        raise ValueError("Supply one small, trusted rules.json")
    from snapshot import _text
    obj = json.loads(_text(path.read_bytes()))
    if not isinstance(obj, dict) or set(obj) != {"rules"} or not isinstance(obj["rules"], list):
        raise ValueError("Invalid rules.json")
    for item in obj["rules"]:
        if not isinstance(item, dict) or set(item) - {"path", "rule", "id"}:
            raise ValueError("Use only id, path and rule entries")
    return obj


def attach_rules(repo, obj):
    if obj is None:
        return
    from snapshot import _git
    (repo / ".ocra").mkdir()
    save(repo / ".ocra/rules.json", obj)
    _git(repo, "add", "--force", "--", ".ocra/rules.json")
    _git(repo, "-c", "user.name=Local", "-c", "user.email=local@example.invalid",
         "commit", "--no-gpg-sign", "-qm", "Review rules", "--only", "--", ".ocra/rules.json")


def execute(a, out, result):
    live = a.action == "review"
    result["skillBuild"] = build_info()
    if a.action == "doctor":
        result.update(status="ready", runtime=probe(True))
        return 0
    if a.artifact and (a.file or a.commit):
        raise ValueError("--artifact cannot be combined with --file or --commit")
    if live and not ((a.file or a.artifact) and a.expect):
        raise ValueError("Review needs --file or --artifact and --expect from a matching plan.")
    rules = custom_rules(a.rules)
    def capture():
        if a.artifact:
            return methods.collect_artifact(a.repo, a.artifact, a.context)
        return collect(a.repo, a.file, a.context, a.commit)

    snap = capture()
    route = methods.route(snap, a.kind, a.reviewer, getattr(a, "focus", None))
    result["routing"] = route
    opts = route["selected"]
    extra = sorted(set(opts) & set(methods.EXTRA))
    config = dict(CONFIG)
    if extra:
        config["plugins"] = ["./reviewers.mjs"]
    # Explicit specialist requests also apply to small changes. Native
    # reviewer file exclusions and the normal limits still apply.
    requested = set(a.reviewer or []) & {"performance", "security", "docs"}
    if requested:
        config["reviewers"] = {name: {"minTier": "trivial"} for name in sorted(requested)}
    result["limits"] = dict(maxConcurrentTasks=config["concurrency"],
                            maxTasksPerBatch=TASKS, maxInitialTokens=BUDGET)
    plugin = (HERE / "reviewers.mjs").read_bytes() if extra else b""
    model = current_model()
    result["model"] = model
    stamp = hashlib.sha256(json.dumps([VERSION, config, result["skillBuild"], model, route, rules, snap["digest"],
                                       hashlib.sha256(plugin).hexdigest()],
                                       sort_keys=True).encode()).hexdigest()
    result.update({k:v for k,v in snap.items() if not k.startswith("_") and k != "digest"})
    result.update(digest=stamp, reviewers=opts, ruleCount=len(rules["rules"]) if rules else 0)
    if live and a.expect != stamp:
        raise ValueError("Inputs changed. Run a new plan for the exact files and rules.")
    if not snap["selected"]:
        result.update(status="no_reviewable_changes", eligible=False)
        return 3 if live or snap["skipped"] else 0
    if live and snap["skipped"]:
        raise ValueError("Some requested inputs are unavailable. Inspect skipped paths and narrow the plan.")
    result["runtime"] = probe(False)
    if extra:
        (out/"reviewers.mjs").write_bytes(plugin)
        inputs = dict(enabled=extra, targets=snap["selected"], context=snap["context"],
                      maskedLocalLinks=snap.get("maskedLocalLinks", 0))
        save(out/"inputs.json", inputs)
    save(out/"config.json", config)
    with tempfile.TemporaryDirectory(prefix="ocra-isolated-") as folder:
        repo = Path(folder)
        materialize(snap, repo)
        attach_rules(repo, rules)
        code, plan, elapsed = run_ocra(repo, out, opts, True)
        if code:
            raise RuntimeError(f"Planning failed (exit {code})")
        jobs = plan["tasks"]
        scope = methods.inventory(plan, opts)
        result["reviewerCoverage"] = scope
        selected = set(plan["selected"])
        scheduled = {f for t in jobs for f in t["files"]}
        blocked = []
        if scope["unscheduled"]:
            blocked.append("reviewer_not_scheduled")
        scope["fileGaps"] = methods.coverage_gaps(jobs, opts, selected)
        if scope["fileGaps"]:
            blocked.append("reviewer_file_gap")
        for reason in ("task_limit", "below_tier", "disabled", "no_guidelines"):
            if any(s.get("reason") == reason for s in scope["skips"]):
                blocked.append(reason)
        if set(scope["scheduled"]) - set(opts):
            blocked.append("unexpected_reviewer")
        if selected != set(snap["selected"]) or scheduled != selected or plan["excluded"]:
            blocked.append("planning_coverage_gap")
        if not jobs or len(jobs) > TASKS or plan["promptTokens"] > BUDGET:
            blocked.append("split_into_smaller_batches")
        if snap["skipped"]:
            blocked.append("skipped_inputs")
        if not (a.file or a.artifact):
            blocked.append("choose_explicit_files")
        warnings = list(plan["warnings"])
        warnings.extend(f"{s['reviewer']} / {s['bundle']}: {s['reason']}" for s in scope["skips"])
        result.update(planSeconds=elapsed, plannedTasks=len(jobs), initialPromptTokens=plan["promptTokens"],
                      planned=sorted(selected), excluded=plan["excluded"], planningWarnings=warnings,
                      eligible=not blocked, blockers=blocked, status="planned")
        if not live:
            return 0
        if blocked:
            result["status"] = "not_started"
            return 3
        result["runtime"] = probe(True)
        if capture()["digest"] != snap["digest"] or build_info() != result["skillBuild"]:
            raise ValueError("Inputs changed before review. Re-plan the selection.")
        if (json.loads((out/"config.json").read_bytes()) != config
                or extra and ((out/"reviewers.mjs").read_bytes() != plugin
                              or json.loads((out/"inputs.json").read_bytes()) != inputs)):
            raise ValueError("Reviewer setup changed before review")
        result["liveStarted"] = True
        code, doc, elapsed = run_ocra(repo, out, opts, False, model)
        state, missing, exit_code = classify(doc, code, selected)
        scope.update(methods.reconcile(jobs, doc.get("tasks", [])))
        scope["actualSkips"] = [s for s in doc.get("skipped", []) if s["reviewer"] in opts]
        ledger = methods.read_claims(out, jobs, snap)
        if ledger:
            result["claims"] = ledger
        if exit_code in (0, 1):
            if (scope["missingTasks"] or scope["unexpectedTasks"]
                    or any(s["reason"] != "no_matching_files" for s in scope["actualSkips"])
                    or ledger.get("missingFiles") or ledger.get("invalid")):
                state, exit_code = "incomplete", 3
            elif ledger.get("contradicted") and exit_code == 0:
                state = "contradicted"
            elif ledger.get("unresolved") and state == "clear":
                state = "needs_evidence"
        result.update(status=state, reviewSeconds=elapsed, ocraExit=code, missing=missing,
                      complete=exit_code in (0, 1), usage=doc.get("usage"),
                      findings=doc.get("findings", []), warnings=doc.get("warnings", []),
                      coverage=doc.get("coverage", []), unverifiedCriticals=doc.get("unverifiedCriticals"))
        if capture()["digest"] != snap["digest"] or build_info() != result["skillBuild"]:
            result.update(status="stale", complete=False)
            return 3
        if result["complete"]:
            result["ocraVerdict"] = doc["verdict"]
            result["verdict"] = ("contradicted" if ledger.get("contradicted") else
                                 "needs_evidence" if ledger.get("unresolved") else doc["verdict"])
        return exit_code


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("doctor", "plan", "review"))
    p.add_argument("--repo", type=Path, default=Path.cwd())
    p.add_argument("--file", action="append", default=[], help="Changed file relative to Git root, repeatable")
    p.add_argument("--artifact", help="One entire text document relative to --repo, even without Git")
    p.add_argument("--kind", choices=methods.KINDS, default="auto", help="Intent used for local method scoring")
    p.add_argument("--focus", choices=("analysis", "design"),
                   help="Substantive intent of a conversational answer, even without headings or numeric metrics")
    p.add_argument("--context", action="append", default=[], help="Read-only context file, repeatable")
    p.add_argument("--commit", help="Single commit against its first parent; default is worktree vs HEAD")
    p.add_argument("--reviewer", action="append", choices=methods.REVIEWERS,
                   help="Replace automatic recommendations. Code defaults to correctness. Repeat for specialists.")
    p.add_argument("--rules", type=Path, help="Explicit trusted rules.json only")
    p.add_argument("--expect", help="Digest from plan with the same arguments")
    a = p.parse_args()
    out = Path(tempfile.mkdtemp(prefix="ocra-result-"))
    result = dict(action=a.action, directory=str(out), liveStarted=False, complete=False)
    try:
        code = execute(a, out, result)
    except KeyboardInterrupt:
        result.update(status="interrupted", complete=False)
        code = 130
    except Exception as exc:
        result.update(status="failed", complete=False, error=str(exc)[:500])
        code = 2
    result["exit"] = code
    save(out/"summary.json", result)
    print(json.dumps(result, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
