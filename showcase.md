# md2pre 演示

Markdown 转 HTML 演示文稿工具

## 项目简介

轻量 Python 工具，Markdown 转 Material Design 演示文稿

### 项目简介

md2pre 是一个轻量 Python 工具，将 Markdown 文件转为 Material Design 风格的 HTML 演示文稿。每张 slide 是独立 HTML 文件，可自由编辑，随处演示。

> 目前已有不少 Markdown 演示工具，本项目的独特之处在于：
>
>1. 效果稳定，易于定制 — 脚本针对特定格式的 Markdown进行处理，输出效果一致且可预期。项目结构简洁明了，便于修改和个性化改造。
>2. 省 token，速度快 — llm只需输出简洁的md。
>3. 无需 Agent — 用户只需在网页端 AI 中按 prompt.md 提供的格式生成内容，即可直接转换为 HTML 演示文稿，无需搭建复杂的Agent 流程。
>4. 适用于轻量级场景 — 适合水课小组展示、课题组快速分享等需要快速出稿、不折腾的场合。

### 核心特性

- Material Design 设计语言，Google 四色体系
- 高信息密度，充分利用每寸屏幕
- 深浅主题一键切换
- 衬线标题 + 无衬线正文，中英文无缝排版

**技术栈**

| 组件 | 选择 |
|------|------|
| 解析 | mistune 3.x AST 模式 |
| 模板 | Jinja2 |
| 高亮 | Pygments material 风格 |
| 公式 | KaTeX CDN |
| CLI | click |

## 使用方法

从安装到生成，三步完成

### 安装依赖

```bash
pip install mistune jinja2 click pygments Pillow
```

### 生成演示

```bash
python md2pre.py your-slides.md
```

输出在 `your-slides/` 目录，打开 `index.html` 即可演示。

### AI 辅助写作

将 `prompt.md` 作为系统提示词，让 AI 生成符合规范的 Markdown，再用脚本转换。

## 排版能力展示

文字、表格、代码、公式的丰富排版效果

### 列表

支持有序列表和无序列表：

1. 按 H1 / H2 / H3 分割 slide
2. H4 自动分栏排列
3. 图片自动检测横竖

- 横图居中显示
- 竖图靠右浮动
- 表格自适应宽度

### 表格与引用

| 特性 | 说明 |
|------|------|
| 标题页 | H1 居中，四色条装饰 |
| 章节页 | H2 左侧彩色边框 |
| 正文页 | H3 左上方蓝色下划线 |
| 小节 | H4 红黄绿轮换 |

> 设计不是装饰，是沟通。每一个视觉选择都应服务于信息传达。

### 代码与数学公式

```python
from dataclasses import dataclass

@dataclass
class Slide:
    index: int
    type: str  # 'title' | 'chapter' | 'content'
    heading: str
    tokens: list

    def render(self):
        template = env.get_template(f"{self.type}_slide.html")
        return template.render(slide=self)
```

行内公式：质能方程 $E = mc^2$，勾股定理 $a^2 + b^2 = c^2$。

行间公式：

$$
\int_{-\infty}^{\infty} e^{-x^2} \, dx = \sqrt{\pi}
$$

### 颜色标签

用 `[red]文字[/red]` 和 `[yellow]文字[/yellow]` 标记重点：

- [red]关键结论[/red] 用红色标签突出
- [yellow]待办事项[/yellow] 用黄色标签标记

## 图片展示

自动检测图片方向，智能排版

### 横版图片

宽大于高的图片居中显示，宽度自适应：

![五条悟](./assets/【哲风壁纸】五条悟-咒术回战.png)

### 竖版图片

高大于宽的图片靠右浮动，左侧文字环绕：

![屏幕截图](./assets/屏幕截图 2026-05-26 112956.png)

竖图在非分栏布局下自动靠右，充分利用页面空间。

## H4 分栏

多个 H4 自动分栏，充分利用横向空间

### 两个 H4 自动两栏

#### 设计原则

界面是有形层次，通过自然光和运动传达物理关系。

#### 动效语言

动画引导注意力，提供反馈，强化空间关系。

### 三个 H4 自动三栏

#### 排版

衬线标题 + 无衬线正文

#### 色彩

Google 四色循环

#### 布局

网格系统保证一致性
