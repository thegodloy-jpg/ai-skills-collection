"""Capture a bounded text diff and create a separate Git repository for Ocra."""
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat
import subprocess
import unicodedata

_MAX = 1_000_000
_DENY = re.compile(
    r"(?:^|/)(?:\.git(?:attributes|config|ignore|modules|credentials)?|\.ocra|\.agents|\.codex|\.ssh|\.aws|\.gnupg|\.kube|"
    r"\.env[^/]*|\.npmrc|\.netrc|\.pypirc|\.docker|\.venv|node_modules|__pycache__|"
    r"agents\.md|sdk|keys?|private_keys?|certs?|credentials?[^/]*|secrets?[^/]*|"
    r"id_(?:rsa|dsa|ed25519|ecdsa)[^/]*|kubeconfig|auth\.json|\.htpasswd)(?:/|$)|"
    r"\.(?:pem|pfx|key|crt|cer|der|jks|p12|pkcs12|keystore|enc|env|xml|tfstate|"
    r"zip|gz|tar|7z|rar|exe|dll|bin|so|o|a|pyc|log|db|sqlite3?|safetensors|pt|onnx)$"
)
_SECRET = re.compile(
    rb"-----BEGIN [^-\r\n]*PRIVATE KEY-----|(?:AKIA|ASIA)[A-Z0-9]{16}|"
    rb"\b(?:gh[pousr]_|github_pat_|glpat-|sk-|xox[baprs]-)[\w-]{16,}|"
    rb"\bBearer\s+[A-Za-z0-9._~+/=-]{12,}|://[^/\s:@]+:[^/\s@]+@|"
    rb"""\b(?:\w*_)?(?:api[_-]?key|access[_-]?key|secret|password|passwd|token)["']?\s*[:=]\s*["'][^"'\r\n]{4,}["']|"""
    rb"(?m:^\s*(?:\w*_)?(?:api[_-]?key|access[_-]?key|secret|password|passwd|token)\s*[:=]\s*[\w./+=-]{8,}\s*$)", re.I
)


class _Skip(ValueError):
    pass


def _check_name(name):
    folded = unicodedata.normalize("NFKC", name).casefold()
    if folded.count("/") != name.count("/") or any(unicodedata.category(ch) == "Cf" for ch in name):
        raise _Skip("unsafe_path")
    if (not name or re.search(r'[\x00-\x1f\x7f\\:*?"<>|~]', folded)
            or any(p in ("", ".", "..") or p.endswith((" ", ".")) or PureWindowsPath(p).is_reserved()
                   for p in folded.split("/"))):
        raise _Skip("unsafe_path")
    if _DENY.search(folded):
        raise _Skip("sensitive_or_reserved_path")


def _git(root, *args, optional=False):
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "TEMP", "TMP", "SYSTEMDRIVE", "COMSPEC"}}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
               GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1", GIT_ALLOW_PROTOCOL="",
               GIT_LITERAL_PATHSPECS="1", LC_ALL="C")
    executable = shutil.which("git")
    if not executable:
        raise ValueError("Git is not installed")
    proc = subprocess.run([
        executable, "--no-optional-locks", "-c", "safe.directory=" + root.as_posix(),
        "-c", "core.fsmonitor=false", "-c", "core.hooksPath=" + os.devnull,
        "-c", "core.autocrlf=false", "-c", "core.untrackedCache=false", *args
    ], cwd=root, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    if proc.returncode and not (optional and proc.returncode == 1):
        raise ValueError(f"git {args[0]} failed ({proc.returncode}); check repository and revision")
    return proc.stdout


def _tree(root, revision):
    entries = {}
    if revision:
        for row in _git(root, "ls-tree", "-rlz", revision).split(b"\0"):
            if row:
                meta, path = row.split(b"\t", 1)
                mode, _, oid, size = meta.split()
                entries[path.decode()] = (mode, oid.decode(), size)
    return entries


def _blob(root, entry):
    mode, oid, size = entry
    if mode not in (b"100644", b"100755"):
        raise _Skip("link_or_submodule")
    if int(size) > _MAX:
        raise _Skip("too_large")
    return _git(root, "cat-file", "blob", oid)


def _workfile(root, name):
    path = root
    for part in name.split("/"):
        path /= part
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise _Skip("link_or_junction")
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not path.resolve().is_relative_to(root):
        raise _Skip("link_or_nonfile")
    if info.st_size > _MAX:
        raise _Skip("too_large")
    with path.open("rb") as f:
        if not os.path.samestat(info, os.fstat(f.fileno())):
            raise _Skip("file_changed")
        return f.read(_MAX + 1)


def _text(data):
    if len(data) > _MAX:
        raise _Skip("too_large")
    if re.search(rb"[\x00-\x08\x0b\x0e-\x1f\x7f]", data):
        raise _Skip("binary")
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        raise _Skip("non_utf8")
    if _SECRET.search(data):
        raise _Skip("possible_credentials")
    return data.replace(b"\r\n", b"\n")


def _digest(snapshot):
    info = {k: v for k, v in snapshot.items() if not k.startswith("_") and k != "digest"}
    for side in ("_before", "_after"):
        info[side] = {name: hashlib.sha256(data).hexdigest() for name, data in snapshot[side].items()}
    return hashlib.sha256(json.dumps(info, sort_keys=True).encode()).hexdigest()


def collect(repo: Path, paths: list[str], context: list[str], commit: str | None) -> dict:
    """Return frozen inputs. Empty paths select all current changes for planning."""
    here = Path(repo).resolve(strict=True)
    root = next((p for p in (here, *here.parents) if (p / ".git").exists()), None)
    if root is None or Path(_git(root, "rev-parse", "--show-toplevel").decode().strip()).resolve() != root:
        raise ValueError("Expected a Git working tree")
    if commit is not None:
        target = _git(root, "rev-parse", "--verify", "--end-of-options", commit + "^{commit}").decode().strip()
        header = _git(root, "cat-file", "commit", target).split(b"\n\n", 1)[0]
        parent = re.search(rb"(?m)^parent ([a-f0-9]+)$", header)
        base = parent[1].decode() if parent else ""
    else:
        base = _git(root, "rev-parse", "--verify", "-q", "HEAD", optional=True).decode().strip()
        target = "WORKTREE"
    old = _tree(root, base)
    if commit is not None:
        new = _tree(root, target)
        available = set(new)
        changes = {p for p in old.keys() | new.keys() if old.get(p) != new.get(p)}
    else:
        available = set(_git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").decode().split("\0")[:-1])
        changes = set(available) | set(old)
        if not paths and base:
            # Prevent repository-defined filters from running during stat comparisons.
            keys = _git(root, "config", "--name-only", "--null", "--list").decode().split("\0")
            disable = [arg for key in keys if re.fullmatch(r"filter\..+\.(clean|process)", key, re.I)
                       for arg in ("-c", key + "=")]
            diff = _git(root, *disable, "diff-index", "--name-only", "--no-renames", "--no-ext-diff",
                        "--no-textconv", "--ignore-submodules=all", "-z", base, "--")
            changes = set(diff.decode().split("\0")[:-1]) | (available - old.keys())
    requested = {n.replace("\\", "/") for n in paths}
    extra = {n.replace("\\", "/") for n in context}
    if requested & extra:
        raise ValueError("Review files and context must be disjoint")
    before, after, skipped, included = {}, {}, {}, []
    size = 0
    for name in sorted((requested if paths else changes) | extra):
        try:
            _check_name(name)
            if name not in available:
                raise _Skip("deleted" if name in old else "missing_or_ignored")
            data = _text(_blob(root, new[name]) if commit is not None else _workfile(root, name))
            if name in extra:
                included.append(name)
                before[name] = data
            else:
                if name in old:
                    previous = _text(_blob(root, old[name]))
                    if data == previous:
                        if paths:
                            skipped[name] = "unchanged"
                        continue
                    before[name] = previous
                    size += len(previous)
                after[name] = data
            size += len(data)
        except _Skip as exc:
            skipped[name] = str(exc)
        except FileNotFoundError:
            skipped[name] = "deleted"
        except OSError:
            skipped[name] = "unreadable"
        if size > 32_000_000:
            raise ValueError("Snapshot exceeds 32 MB; specify a smaller file list")
    result = dict(root=str(root), base=base or "EMPTY", target=target, selected=list(after),
                  context=included, skipped=skipped, _before=before, _after=after)
    result["digest"] = _digest(result)
    return result


def materialize(snapshot: dict, dest: Path) -> None:
    """Write only into an empty directory outside the source checkout."""
    if Path(dest).is_symlink() or Path(dest).is_junction():
        raise ValueError("Destination must not be a link")
    dest = Path(dest).resolve(strict=True)
    if not dest.is_dir() or any(dest.iterdir()) or dest.is_relative_to(Path(snapshot["root"])):
        raise ValueError("Destination must be a fresh empty directory outside the source")
    if _digest(snapshot) != snapshot["digest"]:
        raise ValueError("Snapshot changed")
    before, after = snapshot["_before"], snapshot["_after"]
    names = before.keys() | after.keys()
    for name in names:
        _check_name(name)
    if len({n.casefold() for n in names}) != len(names):
        raise ValueError("Snapshot has colliding paths")
    _git(dest, "init", "-q", "--template=")
    for name, data in before.items():
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
    _git(dest, "add", "--force", "-A")
    _git(dest, "-c", "user.name=Ocra", "-c", "user.email=ocra@example.invalid",
         "commit", "--allow-empty", "--no-gpg-sign", "-qm", "Review baseline")
    for name, data in after.items():
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb" if name in before else "xb") as f:
            f.write(data)
