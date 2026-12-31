# -*- coding: utf-8 -*-
"""verify_html.py — Playwright 校验 HTML 汇报页。

用法：
    python verify_html.py report.html --out _check/html

检查：section 数、导航/TOC 生成、键盘与按钮翻页、无外部请求、无 JS 报错、
1366×768 滚动情况、截图、打印 PDF 页数 = section 数、tabs 切换。
退出码：0 通过；1 有失败项（ERROR）。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("--out", default="_check/html")
    ap.add_argument("--width", type=int, default=1366)
    ap.add_argument("--height", type=int, default=768)
    ap.add_argument("--mobile-width", type=int, default=390)
    ap.add_argument("--mobile-height", type=int, default=844)
    args = ap.parse_args(argv)

    html = Path(args.html).resolve()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    errors, warns = [], []

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("ERROR: 需要安装 playwright (pip install playwright && playwright install chromium)")
        return 1

    def launch(pw):
        """优先 Playwright 自带 chromium；缺失时回退本机 Chrome/Edge。"""
        tried = []
        for kwargs in ({}, {"channel": "chrome"}, {"channel": "msedge"}):
            try:
                return pw.chromium.launch(**kwargs)
            except Exception as e:
                tried.append(str(e).splitlines()[0][:120])
        for exe in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"):
            if Path(exe).exists():
                try:
                    return pw.chromium.launch(executable_path=exe)
                except Exception as e:
                    tried.append(str(e).splitlines()[0][:120])
        raise RuntimeError("无法启动浏览器；请执行 playwright install chromium。已尝试: " + " | ".join(tried))

    with sync_playwright() as pw:
        browser = launch(pw)
        page = browser.new_page(viewport={"width": args.width, "height": args.height})
        external, page_errors, console_errors = [], [], []
        page.on("request", lambda r: external.append(r.url)
                if not r.url.startswith(("file:", "data:", "about:")) else None)
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)

        page.goto(html.as_uri())
        page.wait_for_timeout(200)

        sections = page.eval_on_selector_all(
            "section.sheet", "els => els.map(e => ({id:e.id, nav:e.dataset.nav||''}))")
        n = len(sections)
        print(f"html: {html}\nsections: {n}  {[s['id'] for s in sections]}")
        if n == 0:
            errors.append("没有 section.sheet")
            browser.close()
            print("FAIL: 0 errors? ->", errors)
            return 1
        topnav = page.locator("#topnav a").count()
        toc = page.locator("#toc a").count() if page.locator("#toc").count() else None
        print(f"topnav links: {topnav}  toc links: {toc}")
        if topnav and topnav != n:
            errors.append(f"#topnav 链接数 {topnav} != section 数 {n}")
        if toc is not None and toc != n:
            errors.append(f"#toc 链接数 {toc} != section 数 {n}")

        def visible_ids():
            return page.eval_on_selector_all(
                "section.sheet", "els => els.filter(e => !e.hidden).map(e => e.id)")

        def counter():
            return page.inner_text("#pos").strip().replace(" ", "")

        # 初始页
        if visible_ids() != [sections[0]["id"]]:
            errors.append(f"初始可见页异常: {visible_ids()}")
        # 逐页键盘翻页
        for i in range(1, n):
            page.keyboard.press("ArrowRight")
            page.wait_for_timeout(60)
            vis = visible_ids()
            if vis != [sections[i]["id"]]:
                errors.append(f"ArrowRight -> 期望 {sections[i]['id']} 实际 {vis}")
                break
            if counter() != f"{i+1:02d}/{n:02d}":
                errors.append(f"计数异常: {counter()} != {i+1:02d}/{n:02d}")
        # End / 0 回到首页
        page.keyboard.press("End")
        page.wait_for_timeout(60)
        if visible_ids() != [sections[-1]["id"]]:
            errors.append("End 未到末页")
        page.keyboard.press("Home")
        page.wait_for_timeout(60)
        if visible_ids() != [sections[0]["id"]]:
            errors.append("Home 未到首页")
        # 按钮翻页
        page.click("#next")
        page.wait_for_timeout(60)
        if visible_ids() != [sections[1 % n]["id"]]:
            errors.append("#next 翻页异常")
        page.click("#prev")
        page.wait_for_timeout(60)
        if not page.locator("#prev").is_disabled():
            errors.append("首页时 #prev 应禁用")
        # tabs
        tabs = page.locator("[data-tabs]")
        if tabs.count():
            tid = page.evaluate(
                "() => { const t = document.querySelector('[data-tabs]'); const s = t && t.closest('section.sheet'); return s ? s.id : null }")
            if tid:
                page.evaluate("id => { location.hash = id }", tid)
                page.wait_for_timeout(80)
            btns = tabs.first.locator("button[data-tab]")
            if btns.count() >= 2:
                btns.nth(1).click()
                page.wait_for_timeout(60)
                pressed = btns.nth(1).get_attribute("aria-pressed")
                pane = page.locator("#" + btns.nth(1).get_attribute("data-tab"))
                if pressed != "true" or pane.count() and pane.is_hidden():
                    errors.append("tabs 切换异常")
                btns.nth(0).click()

        # 截图（桌面）与滚动检查
        page.set_viewport_size({"width": args.width, "height": args.height})
        scroll_info = []
        for i, s in enumerate(sections):
            page.evaluate("id => { location.hash = id }", s["id"])
            page.wait_for_timeout(90)
            scroll = page.evaluate(
                "() => ({sh: document.documentElement.scrollHeight, ih: innerHeight, sw: document.documentElement.scrollWidth, iw: innerWidth})")
            scroll_info.append((s["id"], scroll))
            if scroll["sh"] > scroll["ih"] + 2:
                warns.append(f"页面 {s['id']} 在 {args.width}x{args.height} 纵向滚动 {scroll['sh']-scroll['ih']}px")
            if scroll["sw"] > scroll["iw"] + 2:
                warns.append(f"页面 {s['id']} 在 {args.width}x{args.height} 横向滚动 {scroll['sw']-scroll['iw']}px")
            page.screenshot(path=str(out / f"{i+1:02d}-{s['id']}-{args.width}.png"))

        # 手机宽截图
        page.set_viewport_size({"width": args.mobile_width, "height": args.mobile_height})
        for i, s in enumerate(sections[:2]):
            page.evaluate("id => { location.hash = id }", s["id"])
            page.wait_for_timeout(90)
            page.screenshot(path=str(out / f"{i+1:02d}-{s['id']}-{args.mobile_width}.png"))

        # 打印 PDF
        page.set_viewport_size({"width": args.width, "height": args.height})
        page.emulate_media(media="print")
        page.evaluate("id => { location.hash = id }", sections[0]["id"])
        page.wait_for_timeout(100)
        pdf_path = out / (html.stem + ".pdf")
        page.pdf(path=str(pdf_path), format="A4", landscape=True, print_background=True,
                 prefer_css_page_size=True,
                 margin={"top": "12mm", "bottom": "12mm", "left": "12mm", "right": "12mm"})
        print("pdf:", pdf_path)
        try:
            import pymupdf
            doc = pymupdf.open(pdf_path)
            print(f"print pdf pages: {len(doc)}")
            if len(doc) != n:
                errors.append(f"打印 PDF 页数 {len(doc)} != section 数 {n}")
        except ImportError:
            warns.append("未安装 pymupdf，跳过打印页数核对")

        browser.close()

    for u in external:
        errors.append(f"外部请求: {u}")
    for e in page_errors:
        errors.append(f"JS 报错: {e}")
    for e in console_errors:
        warns.append(f"console.error: {e}")

    print()
    for w in warns:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    failed = bool(errors)
    print(f"\n{'FAIL' if failed else 'PASS'}: {len(errors)} errors, {len(warns)} warnings | shots in {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
