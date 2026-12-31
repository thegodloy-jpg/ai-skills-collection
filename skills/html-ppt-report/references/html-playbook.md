# HTML 汇报页手册

起手模板：`assets/report-template.html`（可运行、4 页）。本文件说明它的约定与扩展方式。

## 1. 文件形态

- **单个 HTML 文件**：`<style>`、`<script>`、内联 SVG 全在里面；无外链 CSS/JS/字体/图标/图片。
- `<body>` 结构固定：

```html
<header>… brand + nav + 打印按钮 …</header>
<main class="wrap">
  <section class="sheet" id="cover"    data-nav="封面">…</section>
  <section class="sheet" id="overview" data-nav="总览" hidden>…</section>
  …
</main>
<footer class="wrap pages no-print">上一页 · 01 / 04 · 下一页</footer>
<div id="notice" role="status"></div>
<script>…</script>
```

- `section.sheet` = 一页 = PPT 的一页幻灯片。**顺序即页序**。
- `id` 用语义短词（`overview` / `method` / `decision`），供哈希路由与 PPT 备注互相引用。
- `data-nav` 是章节名（也用作 PPT 页面名称）；JS 用它自动生成 `#topnav` 与 `#toc`，不要在 HTML 里手写导航。
- 除第一页外先写 `hidden`，JS 接管显示；没有 JS 时也能看到内容（打印样式会强制展开全部）。

## 2. 页内结构

每页第一块是标题区：

```html
<div>
  <h1>结论式标题，不超过 2 行</h1>
  <p class="lead">一句话论据。<a href="#method">需要时跳到细节页</a>。</p>
</div>
```

正文再用组件拼：`.kpis`、`.pair`（两栏）、`.block`（卡片）、`.hint`（结论条）、`.tablewrap`、`.term`（终端/命令）、`.def`（定义表）、`.tabs` + 面板、`.track/.event`（时间线）、`.chart`（内联 SVG）、`details`（可折叠细节）。

页脚小字：`<p class="sm">来源 / 口径：…</p>` 放在页末（打印时跟随该页）。

## 3. CSS 约定（最小集）

```css
:root{--navy:#102949;--blue:#145bc6;--teal:#007967;--gold:#aa4b12;--muted:#526883;
  --line:#d6e1ef;--paper:#fff;--bg:#f2f6fb;--night:#102946;--tint:#edf4ff;
  --good:#eaf7f3;--warn:#fff6eb;
  --mono:Consolas,"Cascadia Mono","Liberation Mono",monospace;
  --unit:clamp(15px,1.08vw,18px)}
html{font-size:var(--unit);font-variant-numeric:tabular-nums}
body{margin:0;line-height:1.65;background:var(--bg);color:var(--navy);
  font-family:"Microsoft YaHei UI","PingFang SC","Noto Sans CJK SC",sans-serif}
.wrap{width:min(1320px,93vw);margin:auto}
.sheet{background:#fff;border:1px solid var(--line);border-radius:12px;
  box-shadow:0 6px 25px #253e6310;padding:clamp(22px,2.55vw,44px) clamp(24px,3.1vw,58px);
  display:grid;gap:1.3rem}
.sheet[hidden]{display:none}
```

其余组件类直接看模板 `<style>`：

| 类 | 作用 |
|---|---|
| `.lead` | 副标题/claim（muted，1.065rem） |
| `.pair` / `.pair.six` | 等宽双栏 / 主次双栏 |
| `.stack` | 纵向堆叠，gap 1rem |
| `.block` | 普通卡片 |
| `.hint` / `.hint.good` / `.hint.warn` | 左色条结论条（蓝 / 青绿 / 橙） |
| `.kpis` `.kpi` `.n` `.t` | KPI 数字卡 |
| `.term` `.bar` `.copy` | 深底命令块 + 标题栏 + 复制按钮 |
| `.tablewrap table` `.numeric` | 表格容器；数值列右对齐 |
| `.decision` | “判断→下一步”表 |
| `.def` | 两列定义表（dt 蓝 / dd 正文） |
| `.track` `.event` `.event time` | 时间线 |
| `.tabs button[aria-pressed]` | 切换按钮组 |
| `.chip` / `.chip.d` | 小状态标签（P 蓝 / D 青） |
| `.chart svg` `.legend` | 内联图与图例 |
| `.sm` `.cap` `.muted` | 说明文字 |
| `.no-print` | 打印时隐藏（按钮、交互控件） |

不要引入前端框架、Tailwind、图标库。图标需要时用内联 SVG（16–24px，`aria-hidden="true"`）。

## 4. JS 行为（模板已实现，照搬即可）

1. **哈希路由**：`#overview` → 显示对应 section，其余 `hidden`；导航项 `aria-current="page"`；无哈希时首页。
2. **翻页**：上一页 / 下一页按钮；键盘 `→`/`PageDown`、`←`/`PageUp`、`1–9`、`Home`、`End`/`0`；输入框内不拦截。
3. **进度**：`01 / 04` 计数 + meter 宽度；末页按钮文案改为“回到第一页”。
4. **TOC 自动生成**：读每个 section 的 `data-nav` 填 `#topnav` 与 `#toc`。
5. **打印**：`#print` → `window.print()`；打印前设置每页 `data-print = 文档名 / 页码 + data-nav`。
6. **复制按钮**：`[data-copy]` 指向元素 id，`navigator.clipboard` 失败时回退 `execCommand('copy')`，用 `#notice` 轻提示。
7. **Tabs**（可选）：`[data-tabs]` 内按钮 `data-tab="panelId"`，切换 `aria-pressed` 与目标面板 `hidden`；打印时全部展开。
8. **本地文件分析**（可选）：`<input type="file">` + `File.prototype.slice` 分块读文本，不把文件上传；交互区加 `.no-print`。

约束：JS 里不写死页数（`pages.length` 自适应）；不依赖 `setTimeout` 等异步竞态；`hashchange` 里处理非法 hash（回退首页）。

## 5. 打印样式（给 PDF / 纸质）

```css
@media print{
  @page{size:A4 landscape;margin:12mm}
  html,body{background:#fff;font-size:11px}
  header,.pages,.no-print,#notice{display:none!important}
  .wrap{width:100%}
  main{padding:0}
  .sheet,.sheet[hidden]{display:block!important;border:none;box-shadow:none;
    break-before:page;padding:0}
  .sheet:first-child{break-before:auto}
  .sheet>*{margin-bottom:1.1rem;break-inside:avoid}
  .sheet:before{content:attr(data-print);display:block;font-weight:700;
    color:#426897;margin-bottom:.6rem}
  .term,.term pre{background:#f4f7fc!important;color:#112f4b!important;
    border:1px solid #879eb3}
}
```

- 每页恰好一页 PDF（A4 横向）。`break-before:page` 负责分页；“块不跨页”靠 `break-inside:avoid`。
- 深色终端块打印时转浅色，避免费墨且可读。
- 需要打印时保留 `details[open]` 内容；关闭的面板用 `display:none`（可选按需求改为强制展开）。
- 打印页数 = section 数，是硬验收项。

## 6. 内联 SVG 图表做法

- 固定 `viewBox`（如 `0 0 640 230`），`width:100%; height:auto; max-height:278px`；文字用 `font-size="12"` 起，不设外部字体。
- 先画网格线/坐标轴（`stroke=var(--line)`），再画柱/线，再标数值；每个图配一个 `.legend` 与一段“读图”说明。
- 柱状：每个系列颜色写 `var(--blue)` / `var(--teal)`；数值直接写在柱顶；纵轴写单位。
- 折线：`polyline` 用 `points` 拼坐标；关键点画圆点 + 文字标签；区间可用浅色矩形标注（如“高峰”）。
- 一切数据从同一份 facts 算好坐标后写死到 SVG；**不要用 JS 拼图**（打印/离线更稳）。
- 图表旁边给“数据：…，口径：…，来源：…”；无来源不放图。

示例（单系列柱）：`x = 60 + i*180`、`barW = 56`、`y = baseline - v*scale`、`height = v*scale`；网格 0/半/满三条。

## 7. 交互与可访问性

- 导航、翻页用 `<button>`/`<a href="#id">`，键盘可达；`aria-current`、`aria-pressed`、`aria-controls`、`role="status"` 按模板写。
- `:focus-visible{outline:3px solid #ec9923;outline-offset:3px}`。
- 交互控件默认只影响屏幕展示；打印预览必须检查（交互控件带 `.no-print`）。
- 不用 hover 才能看到关键信息。

## 8. 页面检查清单

- [ ] `section.sheet` 数量 = PPT 页数 = 打印 PDF 页数
- [ ] 每页有 `id` 与 `data-nav`；导航项与页序一致
- [ ] 1366×768、1920×1080 不纵向滚动；390 宽可读
- [ ] 无外链请求（字体/图片/脚本/CSS）
- [ ] 打印每页一张、无跨页块、深色块已转浅
- [ ] 每页有口径/来源脚注；图表有单位
- [ ] 实际看截图：无遮挡、无溢出、无文字被裁
