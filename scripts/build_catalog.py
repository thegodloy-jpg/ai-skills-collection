"""Build the Markdown navigation from catalog.json. Use --check in tests."""

import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
START = "<!-- catalog:start -->"
END = "<!-- catalog:end -->"
BUNDLED = "bundled"
EXTERNAL = "official-install"
PLUGIN_NAMES = {
    "audiogen": "Sound", "google-drive": "Google Drive", "openai-templates": "Default templates",
    "pages": "Pages", "pdf": "PDF", "plugin-management": "Plugin Management",
    "template-creator": "Template Creator", "video-tool": "Video Understanding",
    "work-pets": "Work Pets",
}


def group_skills(catalog):
    groups = {key: {BUNDLED: [], EXTERNAL: []} for key in catalog["categories"]}
    seen = set()
    for entry in catalog["skills"]:
        identifier = entry["id"]
        if identifier in seen:
            raise ValueError(f"Duplicate ID: {identifier}")
        seen.add(identifier)
        tags = entry["tags"]
        if (not isinstance(tags, list) or not tags
                or not all(isinstance(t, str) and t.strip() for t in tags)
                or len({t.casefold() for t in tags}) != len(tags)):
            raise ValueError(f"Invalid tags: {identifier}")
        group = groups[entry["category"]]
        group[entry["distribution"]].append(entry)
    for key, group in groups.items():
        if not re.fullmatch(r"[a-z][a-z0-9-]*", key) or not any(group.values()):
            raise ValueError(f"Empty or invalid category: {key}")
    return groups


def overview(labels, groups):
    local = sum(len(g[BUNDLED]) for g in groups.values())
    other = sum(len(g[EXTERNAL]) for g in groups.values())
    yield f"**{local + other} 项技能** · **{local} 项可安装** · **{other} 项仅索引** · **{len(groups)} 个分类**"
    yield ""
    yield "| 使用场景 | 分类 ID | 可安装 | 仅索引 |"
    yield "|:---|:---|---:|---:|"
    for key, group in groups.items():
        local, other = len(group[BUNDLED]), len(group[EXTERNAL])
        link = "docs/skills.md" if local else "external/README.md"
        local_link = f"[{local}](docs/skills.md#{key})" if local else "—"
        other_link = f"[{other}](external/README.md#{key})" if other else "—"
        yield f"| [{labels[key]}]({link}#{key}) | `{key}` | {local_link} | {other_link} |"


def source_name(entry):
    source = entry["source"]
    if source["kind"] == "official-plugin":
        plugin = source["plugin"]
        return PLUGIN_NAMES.get(plugin, plugin.title())
    if source["kind"] == "product-bundled":
        return "宿主产品内置"
    return f"[查看上游]({source['url']})"


def directory(labels, groups, distribution):
    local = distribution == BUNDLED
    active = {k: g[distribution] for k, g in groups.items() if g[distribution]}
    yield " · ".join(f"[{labels[k]}](#{k})" for k in active)
    for key, entries in active.items():
        yield ""
        yield f'<a name="{key}"></a>'
        yield ""
        yield f"## {labels[key]}（{len(entries)}）"
        yield ""
        if local:
            yield f"`python install.py --category {key} --dry-run`"
            yield ""
            yield "| 技能 | 什么时候用 | 自动补齐 |"
        else:
            yield "| 技能 ID | 用途 | 获取入口 |"
        yield "|:---|:---|:---|"
        for entry in sorted(entries, key=lambda e: e["id"]):
            name = f"`{entry['id']}`"
            if local:
                name = f"[{name}](../{entry['path']}/SKILL.md)"
                if entry.get("explicit_invocation_only"):
                    name += " 手动"
                extra = "、".join(f"`{item}`" for item in entry["dependencies"]) or "—"
            else:
                extra = source_name(entry)
            description = " ".join(entry["description"].splitlines()).replace("|", r"\|")
            yield f"| {name} | {description} | {extra} |"


def render(path, rows):
    text = path.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError(f"Expected one ordered pair of catalog markers in {path}")
    before, after = text.split(START)[0], text.split(END)[1]
    return before + START + "\n\n" + "\n".join(rows) + "\n\n" + END + after


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Only report outdated navigation")
    args = parser.parse_args()
    catalog = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8-sig"))
    labels = catalog["categories"]
    groups = group_skills(catalog)
    pages = {
        "README.md": overview(labels, groups),
        "docs/skills.md": directory(labels, groups, BUNDLED),
        "external/README.md": directory(labels, groups, EXTERNAL),
    }
    rendered = {name: render(ROOT / name, rows) for name, rows in pages.items()}
    stale = False
    for name, text in rendered.items():
        path = ROOT / name
        if text == path.read_text(encoding="utf-8"):
            continue
        if args.check:
            print(f"Outdated: {name}. Run python scripts/build_catalog.py", file=sys.stderr)
            stale = True
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"Updated {name}")
    return int(stale)


if __name__ == "__main__":
    raise SystemExit(main())
