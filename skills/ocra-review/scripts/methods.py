"""Select review methods locally. Scores are priorities, not probabilities."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import re

import snapshot

KINDS = ("auto", "code", "document", "design", "analysis", "answer")
EXTRA = ("scenario", "evidence")
REVIEWERS = ("correctness", "security", "performance", "docs", *EXTRA)
TEXT = {".md", ".mdx", ".markdown", ".txt", ".rst", ".adoc"}
THRESHOLD = 60
# Document role comes from the caller. Only corroborated signals may add a
# scenario check to an answer. A path, a generic verb or a link is not a role.
DESIGN_HEADING = re.compile(r"(?im)^ {0,3}#{1,6}\s+.*(?:架构|方案|设计|验收|回退|\b(?:architecture|design|proposal|rollback|plan)\b)")
MEASURE = re.compile(r"实测|提升|降低|增长|对照|回归|吞吐|时延|基线|延迟|准确率|误报率|throughput|latency|measured|speedup|baseline|increase|decrease|\bp(?:50|90|95|99)\b", re.I)
QUANTITY = re.compile(r"\d\s*(?:[%％]|毫秒|秒|倍|(?:ms|µs|us|s|tps|qps|tok/s|tokens?/s|req/s|gb/s)\b)", re.I)
LOCAL_LINK = re.compile(r"(?i)\]\([ \t]*<?(?:[a-z]:[\\/]|file:|codex:|sandbox:|\\\\|/(?:home|Users|mnt|tmp)/)")


def mask_destinations(raw):
    """Keep labels/line numbers and balanced parentheses. Never open the target."""
    text = raw.decode("utf8")
    chunks, start, count = [], 0, 0
    while match := LOCAL_LINK.search(text, start):
        depth = 1
        for end in range(match.end(), len(text)):
            char = text[end]
            if char in "\r\n":
                break
            if char == "(":
                depth += 1
            if char == ")":
                depth -= 1
                if not depth:
                    break
        if depth:
            raise ValueError("Cannot safely mask a local link. Use a one-line Markdown destination.")
        count += 1
        chunks.extend([text[start:match.start()], f"](urn:ocra:local:{count})"])
        start = end + 1
    return ("".join(chunks) + text[start:]).encode("utf8"), count


def text_signals(raw):
    text = raw.decode("utf8")
    # Quoted examples, destinations and code should not choose extra reviewers.
    text = re.sub(r"(?ms)^ {0,3}(?:\x60{3}|~~~).*?^ {0,3}(?:\x60{3}|~~~)[ \t]*$", "", text)
    text = re.sub(r"(?m)^ {0,3}>.*$|\]\([^\n)]*\)|\x60[^\x60\n]*\x60", "", text)
    text = text.replace("**", "")
    measured = any(MEASURE.search(line) and QUANTITY.search(line) for line in text.splitlines())
    return bool(DESIGN_HEADING.search(text)), measured


def collect_artifact(repo, name, context):
    """One whole document, including unchanged or non-Git input. No directory scan."""
    root = repo.resolve(strict=True)
    target = name.replace("\\", "/")
    if Path(target).suffix.lower() not in TEXT:
        raise ValueError("Use --artifact for text documents only, --file for Git changes")
    names = [target] + [p.replace("\\", "/") for p in context]
    if len({p.casefold() for p in names}) != len(names):
        raise ValueError("Duplicate artifact or context path")
    data, size = {}, 0
    for p in names:
        snapshot._check_name(p)
        data[p] = snapshot._text(snapshot._workfile(root, p))
        size += len(data[p])
        if size > 32_000_000:
            raise ValueError("Snapshot exceeds 32 MB")
    if not data[target].strip():
        raise ValueError("The document is empty")
    raw = data.pop(target)
    safe, masked = mask_destinations(raw)
    after = {target: safe}
    snap = dict(root=str(root), base="EMPTY", target="ARTIFACT", selected=[target],
                maskedLocalLinks=masked, artifactHash=hashlib.sha256(raw).hexdigest(),
                context=sorted(data), skipped={}, _before=data, _after=after)
    snap["digest"] = snapshot._digest(snap)
    return snap


def route(snap, kind="auto", reviewers=None, focus=None):
    files = snap["_after"]
    docs = [p for p in files if Path(p).suffix.lower() in TEXT]
    has_code = len(files) > len(docs)
    features = [text_signals(files[p]) for p in docs] if kind != "code" else []
    design = any(feature[0] for feature in features)
    data = any(feature[1] for feature in features)
    hints = [k for k, yes in (("git-code", has_code), ("text", docs), ("design", design),
                              ("measured-comparison", data), ("answer", kind == "answer")) if yes]
    if not files:
        return dict(kind=kind, signals=[], scores={}, threshold=THRESHOLD, recommended=[],
                    explicit=bool(reviewers), selected=sorted(set(reviewers or [])))
    if kind != "auto" and kind != "code" and not docs:
        raise ValueError("This kind needs a text document. For a code change use --kind code.")
    if focus and (kind != "answer" or focus not in ("design", "analysis")):
        raise ValueError("Use --focus design or analysis only with --kind answer")
    if kind == "code" and snap["target"] == "ARTIFACT":
        raise ValueError("--kind code requires a Git change")
    scores = {"ocra": 100 if has_code or kind == "code" else 0, "bmad": 0, "agent-review": 0}
    if docs and kind != "code":
        # A plain document gets both a logic pass and a claim audit. A simple
        # answer needs the second only, unless it also proposes a design.
        scenario = kind == "design" or focus == "design" or design
        explicit_answer = kind == "answer"
        analytical = kind == "analysis" or focus == "analysis" or data
        scores["bmad"] = 95 if scenario else (70 if analytical else 40 if explicit_answer else 80)
        scores["agent-review"] = 100 if explicit_answer or analytical else 75
    candidates = {"ocra": "correctness", "bmad": "scenario", "agent-review": "evidence"}
    ranked = sorted(scores, key=lambda key: -scores[key])
    auto = [candidates[key] for key in ranked if scores[key] >= THRESHOLD]
    chosen = sorted(set(reviewers or auto))
    return dict(kind=kind, focus=focus, signals=hints, scores=scores, threshold=THRESHOLD,
                scoreMeaning="recommendation_only", methods=candidates,
                recommended=auto, explicit=bool(reviewers), selected=chosen,
                overridden=sorted(set(auto) - set(chosen)))


def inventory(plan, requested):
    jobs = plan["tasks"]
    actual = sorted({t["reviewer"] for t in jobs})
    skipped = [s for s in plan.get("skipped", []) if s["reviewer"] in requested]
    return dict(requested=requested, scheduled=actual, completed=[],
                notRequested=sorted(set(REVIEWERS) - set(requested)),
                unscheduled=sorted(set(requested) - set(actual)), skips=skipped,
                planned=[{k: t[k] for k in ("taskId", "reviewer", "files")} for t in jobs])


def coverage_gaps(jobs, requested, selected):
    # Co-scheduled correctness cannot mask a missing evidence or scenario pass.
    texts = {p for p in selected if Path(p).suffix.lower() in TEXT}
    gaps = {}
    for reviewer in requested:
        if reviewer not in (*EXTRA, "correctness"):
            continue  # native scoped reviewers explicitly ignore some files
        target = texts if reviewer in EXTRA else set(selected)
        assigned = {p for t in jobs if t["reviewer"] == reviewer for p in t["files"]}
        if target != assigned:
            gaps[reviewer] = sorted(target ^ assigned)
    return gaps


def reconcile(planned, actual):
    """A finished task on the same file cannot cover a different reviewer's job."""
    def key(job):
        return job["taskId"], job["reviewer"], tuple(sorted(job["files"]))
    want = Counter(map(key, planned))
    got = Counter(key(job) for job in actual if job.get("status") == "completed" and not job.get("ended"))
    missing = want - got
    unexpected = got - want
    finished = {r for _, r, _ in want} - {r for _, r, _ in (missing + unexpected)}
    return {"completed": sorted(finished), "completedTasks": sum((got & want).values()),
            "missingTasks": sorted(missing.elements()),
            "unexpectedTasks": sorted(unexpected.elements())}


def read_claims(out, jobs, snap):
    """Check literal anchors in the frozen inputs. Entailment remains a review judgment."""
    expected = {p for job in jobs if job["reviewer"] == "evidence" for p in job["files"]}
    path = out / "claims.jsonl"
    rows, covered, errors = [], set(), []
    if not expected:
        return {}
    if path.exists():
        if path.stat().st_size > 4_000_000:
            raise ValueError("Evidence record too large")
        for line in path.read_text(encoding="utf8").splitlines():
            batch = json.loads(line)
            p = batch["file"]
            if p not in expected:
                errors.append("unexpected_target")
                continue
            for item in batch["items"]:
                if (item.get("status") not in {"supported", "contradicted", "unresolved", "not_applicable"}
                        or item.get("basis") not in {"source", "measurement", "inference", "assumption", "proposal"}
                        or (item["status"] == "not_applicable") != (item["basis"] == "proposal")
                        or (item["status"] == "supported" and item["basis"] not in {"source", "measurement"})
                        or not item.get("reason", "").strip()):
                    errors.append("invalid_evidence_class")
                    continue
                quote = item["quote"]
                text = snap["_after"][p].decode("utf8")
                if not quote.strip() or quote not in text:
                    errors.append("invalid_target_quote")
                    continue
                row = dict(item, file=p, line=text[:text.index(quote)].count("\n") + 1)
                source, excerpt = item.get("source"), item.get("excerpt")
                if source or excerpt or item["status"] in ("supported", "contradicted"):
                    if not source or source == p or not excerpt or not excerpt.strip():
                        errors.append("missing_external_anchor")
                        continue
                    raw = snap["_after"].get(source, snap["_before"].get(source, b""))
                    evidence = raw.decode("utf8")
                    if excerpt not in evidence:
                        errors.append("invalid_source_quote")
                        continue
                    row["sourceLine"] = evidence[:evidence.index(excerpt)].count("\n") + 1
                rows.append(row)
                covered.add(p)
    return dict(items=rows, missingFiles=sorted(expected - covered), invalid=errors,
                unresolved=sum(r["status"] == "unresolved" for r in rows),
                contradicted=sum(r["status"] == "contradicted" for r in rows))
