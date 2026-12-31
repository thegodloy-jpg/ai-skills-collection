#!/usr/bin/env python3
"""离线浏览技能目录，按名称或分类安装技能并自动补齐依赖。"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parent


def _load_installer():
    """Reuse the bundled official installer's validation and copy routines."""
    scripts = REPO_ROOT / "skills" / "skill-installer" / "scripts"
    spec = importlib.util.spec_from_file_location(
        "_collection_upstream_installer", scripts / "install-skill-from-github.py"
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot load the bundled official skill installer.")
    module = importlib.util.module_from_spec(spec)
    # dataclasses needs its module registered; github_utils is a sibling import.
    sys.modules[spec.name] = module
    sys.path.insert(0, str(scripts))
    previous_bytecode_setting = sys.dont_write_bytecode
    # 导入帮助函数也不生成缓存，避免改动来源文件集合而破坏 SHA256 预检。
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous_bytecode_setting
        sys.path.pop(0)
    return module


def _categories(catalog, requested):
    labels = catalog["categories"]
    for key in dict.fromkeys(requested or labels):
        if key not in labels:
            raise ValueError(f"未知分类 {key}，请用 --list 查看分类 ID。")
        entries = [e for e in catalog["skills"] if e["category"] == key]
        yield key, labels[key], entries


def _browse(catalog, categories, search):
    term = search.strip().casefold() if search is not None else ""
    if search is not None and not term:
        raise ValueError("--search 需要非空关键词。")
    found = False
    for key, label, entries in _categories(catalog, categories):
        if term:
            entries = [
                e for e in entries
                if any(term in field.casefold() for field in (
                    key, label, e["id"], e["name"], e["description"], *e["tags"]
                ))
            ]
            if not entries:
                continue
        found = True
        count = sum(e["distribution"] == "bundled" for e in entries)
        print(f"{key:<15} {label}  可安装 {count}  仅索引 {len(entries) - count}")
        if categories or term:
            for entry in entries:
                status = "可安装" if entry["distribution"] == "bundled" else "仅索引"
                print(f"  [{status}] {entry['id']}  {entry['description']}")
    if not found:
        print("未找到匹配的技能。")
    elif not categories and not term:
        print("用 --list --category 分类ID 查看详情，或用 --search 关键词 搜索。")


def _category_skills(catalog, categories):
    requested = []
    skipped = 0
    for key, label, entries in _categories(catalog, categories):
        bundled = [e["id"] for e in entries if e["distribution"] == "bundled"]
        if not bundled:
            raise ValueError(f"{key}（{label}）没有可安装的技能，请查阅 external/README.md。")
        requested.extend(bundled)
        skipped += len(entries) - len(bundled)
    if skipped:
        print(f"跳过 {skipped} 个仅索引条目。安装方式见 external/README.md。")
    return requested


def _select_skills(entries, requested, error_type):
    by_id = {entry["id"]: entry for entry in entries}
    selected = []
    visited = set()
    visiting = set()

    def visit(identifier):
        entry = by_id.get(identifier)
        if entry is None:
            matches = [entry for entry in entries if entry["name"] == identifier]
            if len(matches) != 1:
                raise error_type(f"Unknown or ambiguous skill: {identifier}")
            entry = matches[0]
        identifier = entry["id"]
        if entry["distribution"] != "bundled":
            source = entry.get("source", {})
            official = source.get("url") or (
                "the official Codex plugin/skill entry for "
                + source.get("plugin", identifier)
            )
            raise error_type(
                f"{identifier} requires official installation and is not bundled. "
                f"Use {official}."
            )
        if identifier in visiting:
            raise error_type(f"Dependency cycle detected: {identifier}")
        if identifier in visited:
            return
        visiting.add(identifier)
        # 别名技能依赖共享正文；递归补齐并去重，避免只安装入口后无法使用。
        for dependency in entry.get("dependencies", []):
            visit(dependency)
        visiting.remove(identifier)
        visited.add(identifier)
        selected.append(entry)

    identifiers = requested if requested is not None else [
        entry["id"] for entry in entries if entry["distribution"] == "bundled"
    ]
    for identifier in identifiers:
        visit(identifier)
    return selected


def _path_present(path):
    """Count broken links as occupied and propagate access errors."""
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    return True


def _preflight(selected, destination, installer):
    source_root = (REPO_ROOT / "skills").resolve()
    destination = destination.expanduser().resolve()
    if destination == source_root or source_root in destination.parents:
        raise installer.InstallError("Destination must be outside this checkout's skills directory.")
    # Check the existing parent without creating a probe file during a dry run.
    ancestor = destination
    try:
        while not _path_present(ancestor) and ancestor != ancestor.parent:
            ancestor = ancestor.parent
    except NotADirectoryError as error:
        raise installer.InstallError(f"Destination parent is not a directory: {destination}") from error
    if not ancestor.is_dir():
        raise installer.InstallError(f"Destination or parent is not a directory: {ancestor}")
    if not os.access(ancestor, os.W_OK | os.X_OK):
        raise installer.InstallError(f"Destination or parent is not writable: {ancestor}")

    planned = []
    targets = set()
    # 所有来源、清单和目标统一预检后才复制；已存在任一目标就整批停止，不覆盖。
    # 预检覆盖可预知失败，不能代替文件系统事务或阻止其他进程随后修改目标。
    for entry in selected:
        name = entry["name"]
        installer._validate_skill_name(name)
        relative = entry["path"]
        installer._validate_relative_path(relative)
        source = REPO_ROOT / relative
        resolved = source.resolve()
        if source_root not in resolved.parents:
            raise installer.InstallError(f"Source must be inside skills/: {relative}")
        installer._validate_skill(str(source), str(REPO_ROOT))

        expected = entry.get("files_sha256")
        if not isinstance(expected, dict) or not expected:
            raise installer.InstallError(f"Missing files_sha256 manifest for {entry['id']}.")
        actual = {
            path.relative_to(source).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in source.rglob("*") if path.is_file()
        }
        if actual != expected:
            raise installer.InstallError(f"File inventory or SHA256 mismatch for {entry['id']}.")

        target = destination / name
        if target in targets or _path_present(target):
            raise installer.InstallError(f"Destination already exists or is duplicated: {target}")
        targets.add(target)
        planned.append((source, target))
    return planned


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--list", action="store_true", help="查看分类概览，配合 --category 查看详情")
    selection.add_argument("--search", metavar="TEXT", help="搜索名称、用途、分类和标签，可配合 --category")
    selection.add_argument("--all", action="store_true", help="安装全部可安装技能")
    selection.add_argument("--skills", nargs="+", metavar="NAME", help="安装指定技能及其依赖")
    parser.add_argument("--category", nargs="+", action="extend", metavar="ID",
                        help="按分类 ID 安装，配合 --list 或 --search 时仅筛选结果")
    parser.add_argument("--dry-run", action="store_true", help="预检来源和目标，列出安装计划，不写入文件")
    parser.add_argument("--dest", type=Path, metavar="DIR",
                        help="安装目录，默认为 $CODEX_HOME/skills 或 ~/.codex/skills")
    args = parser.parse_args(argv)
    browsing = args.list or args.search is not None
    if browsing and (args.dry_run or args.dest is not None):
        parser.error("查询时不能指定 --dry-run 或 --dest。")
    if args.category and (args.all or args.skills):
        parser.error("--category 不能与 --all 或 --skills 同用。")
    if not (browsing or args.all or args.skills or args.category):
        parser.error("请选择 --list、--search、--category、--skills 或 --all。")

    try:
        catalog = json.loads((REPO_ROOT / "catalog.json").read_text(encoding="utf-8-sig"))
        if browsing:
            _browse(catalog, args.category, args.search)
            return 0
        requested = _category_skills(catalog, args.category) if args.category else args.skills
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    installer = _load_installer()
    try:
        destination = args.dest or Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "skills"
        selected = _select_skills(catalog["skills"], requested, installer.InstallError)
        planned = _preflight(selected, destination, installer)
        if args.dry_run:
            print(f"预检通过，计划安装 {len(planned)} 个技能（含依赖），未写入文件。")
            for _, target in planned:
                print(f"  {target.name}  {target}")
            return 0
        for source, target in planned:
            installer._copy_skill(str(source), str(target))
            print(f"Installed {target.name} to {target}")
        print(f"Installed {len(planned)} bundled skills. Restart Codex to load them.")
        return 0
    except (installer.InstallError, OSError, ValueError, KeyError, TypeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    # Keep localized output readable in redirected files and Windows pipes.
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
