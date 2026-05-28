

# md2pre

> Markdown → 演示文稿。一条命令，每页独立 HTML。

[English](./README.md)

在线演示，处理showcase.md而得：https://woyeyao.github.io/md2pre/showcase/index.html

轻量 Python 工具，将 Markdown 转为 Material Design 风格的 HTML 演示文稿。每张 slide 是独立 HTML 文件——自由编辑，随处演示。

目前已有不少 Markdown 演示工具，本项目的独特之处在于：

    1. 效果稳定，易于定制 — 脚本针对特定格式的 Markdown进行处理，输出效果一致且可预期。项目结构简洁明了，便于修改和个性化改造。
  2. 省 token，速度快 — llm只需输出简洁的md。
        3. 无需 Agent — 用户只需在网页端 AI 中按 prompt.md 提供的格式生成内容，即可直接转换为 HTML 演示文稿，无需搭建复杂的Agent 流程。
  4. 适用于轻量级场景 — 适合水课小组展示、课题组快速分享等需要快速出稿、不折腾的场合。

## 设计语言

- **Material Design** — Google 四色、阴影层级、清晰排版
- **高信息密度** — 文字、表格、图片、代码、公式同台共演
- **深浅主题** — 一键切换，URL 参数驱动，无闪烁
- **衬线标题 + 无衬线正文** — Noto SC，中英文无缝排版

## 依赖

```
pip install mistune jinja2 click pygments Pillow
```

| 包 | 用途 |
|----|------|
| mistune | Markdown → AST |
| jinja2 | HTML 模板 |
| click | 命令行 |
| pygments | 代码高亮 |
| Pillow | 图片方向检测 |

数学公式使用 [KaTeX](https://katex.org/) CDN 渲染——**需要联网**。无需本地安装。不含公式的 slide 不加载外部资源。

## 工作流

1. 将 `prompt.md` 作为系统提示词，让 AI 生成符合演示规范的 Markdown
2. 保存为 `.md` 文件
3. 运行转换：

```bash
python md2pre.py your-slides.md
```

4. 浏览器打开 `your-slides/index.html`

输出结构：

```
your-slides/
  index.html        # 打开这个
  style.css
  main.js
  slides/
    slide-000.html
    slide-001.html
    ...
  images/
```

## Markdown 语法

```markdown
# 标题页

演示人 · 时间

## 章节页

章节副标题，可写简介

### 正文页标题

#### 小节标题 — 2~4 个自动分栏

正文内容，支持 **加粗** 和 `行内代码`。

> 引用渲染为绿色圆角卡片。

| 列 A | 列 B |
|------|------|
| 1    | 2    |

行内公式 $E = mc^2$，行间公式：

$$
\int_{-\infty}^{\infty} e^{-x^2} dx = \sqrt{\pi}
$$

![图片](path/to/image.png)

[red]红色标签[/red] 和 [yellow]黄色标签[/yellow]
```

- `#` → 标题页（居中，四色条；下方首段为副标题）
- `##` → 章节页（左侧彩色边框；下方首段为副标题）
- `###` → 正文页标题（左上方，蓝色下划线）
- `####` → 小节（红→黄→绿轮换）
- `>` → 绿色圆角卡片
- 图片：横图居中，竖图靠右浮动
- `[red]...[/red]` / `[yellow]...[/yellow]` → 颜色标签

## 导航

| 按键 | 操作 |
|------|------|
| `←` `↑` `PageUp` | 上一页 |
| `→` `↓` `空格` `PageDown` | 下一页 |
| `Home` / `End` | 首页 / 末页 |
| `F` | 切换全屏 |

点击左侧 15% 边缘 → 上一页，右侧 15% → 下一页。

## 许可证

MIT
