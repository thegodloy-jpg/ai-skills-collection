# -*- coding: utf-8 -*-
"""check_deck.py — PPTX 结构与文本校验。

用法：
    python check_deck.py deck.pptx
    python check_deck.py deck.pptx --html report.html --privacy
    python check_deck.py deck.pptx --html report.html --pdf deck.pdf --privacy

退出码：0 通过；1 有失败项（ERROR）；警告（WARN）不影响退出码。
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

from pptx import Presentation
from pptx.enum.action import PP_ACTION

STD_PATTERNS = {
    "IP": r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}(?:\.\d{1,3})?\b",
    "日期": r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b|\d{4}年\d{1,2}月\d{1,2}日|\b\d{1,2}月\d{1,2}日",
    "时刻": r"\b\d{1,2}:\d{2}(?::\d{2})?\b",
    "邮箱": r"[\w.+-]+@[\w-]+\.[\w.-]+",
    "本机路径": r"[A-Za-z]:\\",
    "长编号": r"\b\d{8}-\d{3,6}\b",
    "请求ID": r"\bchatcmpl-[\w-]+|\b[a-f0-9]{24,}\b",
}


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s.replace("−", "-"))


def shape_texts(slide):
    out = []
    for sh in slide.shapes:
        if sh.has_text_frame and sh.text.strip():
            out.append(sh.text)
        if getattr(sh, "has_table", False) and sh.has_table:
            for row in sh.table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        out.append(cell.text)
    return out


def overflow_warnings(slide):
    warns = []
    for sh in slide.shapes:
        if not sh.has_text_frame:
            continue
        text = sh.text.strip()
        if not text:
            continue
        try:
            w = sh.width / 914400
            h = sh.height / 914400
        except Exception:
            continue
        if w <= 0 or h <= 0:
            continue
        sizes = [r.font.size.pt for p in sh.text_frame.paragraphs
                 for r in p.runs if r.font.size is not None]
        if not sizes:
            continue
        size = max(sizes)
        lines = 0
        for p in sh.text_frame.paragraphs:
            line = "".join(r.text for r in p.runs)
            if not line:
                lines += 1
                continue
            width = 0.0
            for ch in line:
                width += (1.0 if ord(ch) > 0x2E7F else 0.55) * size / 72.0
            lines += max(1, math.ceil(width / max(w, 0.01)))
        need = lines * size * 1.32 / 72.0 + 0.03
        if need > h * 1.2:
            warns.append(f"疑似文字溢出 {sh.name!r}: 估算需 {need:.2f}in > 框高 {h:.2f}in | {text[:24]!r}")
    return warns


def check_html(html_path: Path):
    s = html_path.read_text(encoding="utf-8", errors="replace")
    secs = re.findall(r"<section\b[^>]*>", s, flags=re.I)
    items = []
    for tag in secs:
        cls = re.search(r'class="([^"]*)"', tag)
        if not cls or "sheet" not in cls.group(1).split():
            continue
        sid = re.search(r'id="([^"]+)"', tag)
        nav = re.search(r'data-nav="([^"]+)"', tag)
        items.append((sid.group(1) if sid else "", nav.group(1) if nav else ""))
    return items


def main(argv=None):
    ap = argparse.ArgumentParser(description="PPTX 结构与文本校验")
    ap.add_argument("deck")
    ap.add_argument("--html", help="对应 HTML，比对 section 数与 data-nav")
    ap.add_argument("--pdf", help="渲染后的 PDF，比对页数与文本")
    ap.add_argument("--privacy", action="store_true", help="检查时间/IP/账号等敏感模式")
    ap.add_argument("--forbid", action="append", default=[], help="自定义禁止正则（可多次）")
    ap.add_argument("--allow", action="append", default=[],
                    help="隐私检查豁免：命中行包含该正则时不报（可多次），例如命令行里的 HH:MM")
    ap.add_argument("--min-notes", type=int, default=40, help="每页备注最少字符数（默认 40）")
    ap.add_argument("--strict", action="store_true", help="警告也视为失败")
    args = ap.parse_args(argv)

    errors, warns = [], []
    prs = Presentation(args.deck)
    slides = list(prs.slides)
    sw, sh = prs.slide_width, prs.slide_height
    tol = 12700 * 2  # 2pt

    all_text_parts = []
    print(f"file: {args.deck}")
    print(f"slides: {len(slides)}  size: {sw/914400:.3f} x {sh/914400:.3f} in")
    print("idx  name         shapes charts tables notes  links")
    for i, slide in enumerate(slides, 1):
        name = slide._element.cSld.get("name") or ""
        notes = slide.notes_slide.notes_text_frame.text.strip() if slide.has_notes_slide else ""
        n_chart = sum(1 for x in slide.shapes if getattr(x, "has_chart", False) and x.has_chart)
        n_table = sum(1 for x in slide.shapes if getattr(x, "has_table", False) and x.has_table)
        n_links = 0
        for shp in slide.shapes:
            if shp.left is None or shp.top is None or shp.width is None or shp.height is None:
                continue
            if (shp.left < -tol or shp.top < -tol
                    or shp.left + shp.width > sw + tol
                    or shp.top + shp.height > sh + tol):
                errors.append(f"p{i} 形状越界: {shp.name!r} "
                              f"({shp.left/914400:.2f},{shp.top/914400:.2f},"
                              f"{shp.width/914400:.2f}x{shp.height/914400:.2f})")
            try:
                act = shp.click_action
            except Exception:
                act = None
            if act is not None and act.action == PP_ACTION.NAMED_SLIDE:
                if act.target_slide is None:
                    errors.append(f"p{i} 内链无目标: {shp.name!r}")
                else:
                    n_links += 1
        if len(notes) < args.min_notes:
            warns.append(f"p{i} 备注过短 ({len(notes)} 字): {name}")
        for w in overflow_warnings(slide):
            warns.append(f"p{i} {w}")
        for tx in shape_texts(slide):
            all_text_parts.append((f"p{i}", tx))
        if notes:
            all_text_parts.append((f"p{i}-notes", notes))
        print(f"{i:>3}  {name:<11} {len(slide.shapes):>5} {n_chart:>6} {n_table:>6} {len(notes):>5} {n_links:>6}")

    # HTML 对照
    if args.html:
        items = check_html(Path(args.html))
        print(f"\nhtml sections: {len(items)}  {[n for _, n in items]}")
        if len(items) != len(slides):
            errors.append(f"HTML section 数 {len(items)} != PPT 页数 {len(slides)}")
        slide_names = [s._element.cSld.get("name") or "" for s in slides]
        navs = [n for _, n in items]
        if all(navs) and all(slide_names) and navs != slide_names:
            warns.append(f"HTML data-nav 与 PPT 页面名不一致: {navs} vs {slide_names}")

    # PDF 对照
    if args.pdf:
        try:
            import pymupdf
            doc = pymupdf.open(args.pdf)
            print(f"pdf pages: {len(doc)}")
            if len(doc) != len(slides):
                errors.append(f"PDF 页数 {len(doc)} != PPT 页数 {len(slides)}")
            else:
                for i, slide in enumerate(slides):
                    page_text = norm(doc[i].get_text())
                    missing = []
                    for tx in shape_texts(slide):
                        t = norm(tx)
                        if len(t) >= 4 and t not in page_text:
                            missing.append(tx.strip().replace("\n", " ")[:28])
                    if missing:
                        warns.append(f"p{i+1} 渲染文本未找到 {len(missing)} 处: {missing[:4]}")
        except ImportError:
            warns.append("未安装 pymupdf，跳过 --pdf 检查")
        except Exception as e:
            errors.append(f"PDF 检查失败: {type(e).__name__}: {e}")

    # 隐私 / 自定义正则
    patterns = dict(STD_PATTERNS)

    def allow_line(tx: str, pos: int) -> bool:
        if not args.allow:
            return False
        lo = tx.rfind("\n", 0, pos) + 1
        hi = tx.find("\n", pos)
        line = tx[lo:hi if hi >= 0 else len(tx)]
        return any(re.search(a, line) for a in args.allow)

    if args.privacy:
        hits = {}
        for label, rx in patterns.items():
            for where, tx in all_text_parts:
                for m in re.finditer(rx, tx):
                    if allow_line(tx, m.start()):
                        continue
                    hits.setdefault(label, []).append(f"{where}: {m.group(0)}")
        for label, vals in hits.items():
            uniq = sorted(set(vals))
            errors.append(f"隐私模式[{label}] {len(uniq)} 处: {uniq[:5]}")
        if not hits:
            print("privacy: OK")
    for rx in args.forbid:
        bad = [(w, m.group(0)) for w, tx in all_text_parts for m in re.finditer(rx, tx)
               if not allow_line(tx, m.start())]
        if bad:
            errors.append(f"禁止模式 {rx!r}: {bad[:6]}")

    print()
    for w in warns:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    failed = bool(errors) or (args.strict and bool(warns))
    print(f"\n{'FAIL' if failed else 'PASS'}: {len(errors)} errors, {len(warns)} warnings")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
