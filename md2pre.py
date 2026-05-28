#!/usr/bin/env python3
"""md2pre - Convert Markdown files into HTML presentation slides."""

import os
import re
import json
import shutil
import hashlib
import html as html_module
from urllib.parse import unquote

import click
import mistune
from mistune.plugins.table import table as table_plugin
from jinja2 import Template
from pygments import highlight
from pygments.lexers import get_lexer_by_name, TextLexer
from pygments.formatters import HtmlFormatter

try:
    from PIL import Image as PILImage
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

KATEX_CSS = (
    '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/'
    'katex@0.16.11/dist/katex.min.css" crossorigin="anonymous">'
)
KATEX_JS = (
    '<script defer src="https://cdn.jsdelivr.net/npm/'
    'katex@0.16.11/dist/katex.min.js" crossorigin="anonymous"></script>\n'
    '<script defer src="https://cdn.jsdelivr.net/npm/'
    'katex@0.16.11/dist/contrib/auto-render.min.js" crossorigin="anonymous"'
    ' onload="renderMathInElement(document.body,{delimiters:['
    '{left:\'$$\',right:\'$$\',display:true},'
    '{left:\'$\',right:\'$\',display:false}]});"></script>'
)

THEME_SCRIPT = (
    '<script>(function(){var t=new URLSearchParams(location.search)'
    '.get("theme");if(t)document.documentElement.setAttribute'
    '("data-theme",t);})();</script>'
)

COLOR_TAG_RE = re.compile(
    r'\[(red|yellow|blue|green)\](.*?)\[/\1\]', re.DOTALL
)

# ---------------------------------------------------------------------------
# Jinja2 Templates
# ---------------------------------------------------------------------------

SLIDE_TEMPLATE = Template('''\
<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=1920">
  <title>{{ title }}</title>
  <link rel="stylesheet" href="../style.css">
  {{ theme_script }}
  {{ katex_css }}
</head>
<body>
  <div class="slide slide--{{ type }}{% if scrollable %} slide--scrollable{% endif %}">
    {{ content }}
    <span class="slide__page">{{ page }}</span>
  </div>
  {{ katex_js }}
</body>
</html>
''')

INDEX_TEMPLATE = Template('''\
<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{{ title }}</title>
  <link rel="stylesheet" href="style.css?v=2">
  <style>
    .nav-zone { position: fixed; top: 48px; bottom: 0; z-index: 10; cursor: pointer; }
    .nav-zone--prev { left: 0; width: 15%; }
    .nav-zone--next { right: 0; width: 15%; }
    :fullscreen .nav-zone { top: 0; }
    .nav-zone--prev:hover { background: linear-gradient(90deg, rgba(0,0,0,.04), transparent); }
    .nav-zone--next:hover { background: linear-gradient(270deg, rgba(0,0,0,.04), transparent); }
  </style>
</head>
<body>
  <nav class="nav-bar">
    <span class="nav-bar__title">{{ title }}</span>
    <span class="nav-bar__counter" id="slide-counter">1 / {{ total }}</span>
    <div class="nav-bar__actions">
      <button class="nav-bar__btn" id="theme-toggle" title="切换主题">Theme</button>
      <button class="nav-bar__btn" id="fs-toggle" title="全屏 (F)">Fullscreen</button>
    </div>
  </nav>
  <iframe id="slide-frame" class="slide-frame" src="slides/slide-000.html"></iframe>
  <div class="nav-zone nav-zone--prev" id="nav-prev"></div>
  <div class="nav-zone nav-zone--next" id="nav-next"></div>
  <script>
    window.__slides = {{ slides_json }};
  </script>
  <script src="main.js"></script>
</body>
</html>
''')

# ---------------------------------------------------------------------------
# Math Protection
# ---------------------------------------------------------------------------

_math_store = {}


def _make_math_key(original, kind):
    key = '\x00MATH_' + hashlib.md5(original.encode()).hexdigest()[:12] + '\x00'
    _math_store[key] = (original, kind)
    return key


def _math_display_repl(m):
    return _make_math_key(m.group(1), 'display')


def _math_inline_repl(m):
    return _make_math_key(m.group(1), 'inline')


def protect_math(text):
    """Replace math expressions with placeholders before markdown parsing.

    Skips content inside backtick code spans to avoid corrupting code.
    """
    _math_store.clear()
    # Split by backtick code spans: odd indices are code, even are normal text
    parts = re.split(r'(`[^`]*`)', text)
    for i in range(0, len(parts), 2):
        # Only protect math in non-code parts
        parts[i] = re.sub(r'\$\$([\s\S]+?)\$\$', _math_display_repl, parts[i])
        parts[i] = re.sub(r'(?<!\$)\$(?!\$)(.+?)(?<!\$)\$(?!\$)', _math_inline_repl, parts[i])
    return ''.join(parts)


def restore_math_in_html(html_text):
    """Replace math placeholders with KaTeX markup in rendered HTML."""
    for key, (content, kind) in _math_store.items():
        escaped_key = html_module.escape(key)
        if kind == 'display':
            replacement = f'$${content}$$'
        else:
            replacement = f'${content}$'
        html_text = html_text.replace(escaped_key, replacement)
        html_text = html_text.replace(key, replacement)
    return html_text


# ---------------------------------------------------------------------------
# Color Tag Processing
# ---------------------------------------------------------------------------

def process_color_tags(text):
    """Convert [red]text[/red] to <span class="tag-red">text</span>."""
    return COLOR_TAG_RE.sub(
        lambda m: f'<span class="tag-{m.group(1)}">{m.group(2)}</span>',
        text
    )


# ---------------------------------------------------------------------------
# Image Handling
# ---------------------------------------------------------------------------

def copy_image(src_path, images_dir):
    """Copy image to output/images/ and return filename."""
    filename = os.path.basename(src_path)
    dest = os.path.join(images_dir, filename)
    shutil.copy2(src_path, dest)
    return filename


def get_image_class(filepath):
    """Determine image class based on dimensions using PIL."""
    if not HAS_PIL:
        return 'img-landscape'
    try:
        with PILImage.open(filepath) as img:
            w, h = img.size
            return 'img-landscape' if w > h else 'img-portrait'
    except Exception:
        return 'img-landscape'


# ---------------------------------------------------------------------------
# Code Highlighting
# ---------------------------------------------------------------------------

_pygments_formatter = HtmlFormatter(style='material', noclasses=False)


def highlight_code(code, lang):
    """Highlight code with Pygments."""
    try:
        lexer = get_lexer_by_name(lang)
    except Exception:
        lexer = TextLexer()
    return highlight(code, lexer, _pygments_formatter)


# ---------------------------------------------------------------------------
# AST Token Renderer
# ---------------------------------------------------------------------------

def _render_inline(children):
    """Render inline children tokens to HTML."""
    if not children:
        return ''
    return ''.join(_render_token(t) for t in children)


def _render_token(tok):
    """Render a single AST token to HTML."""
    t = tok.get('type', '')

    if t in ('blank_line', 'blank'):
        return ''

    if t == 'text':
        raw = tok.get('raw', '')
        raw = process_color_tags(raw)
        return restore_math_in_html(raw)

    if t == 'paragraph':
        return f'<p>{_render_inline(tok.get("children", []))}</p>'

    if t == 'heading':
        level = tok.get('attrs', {}).get('level', 1)
        inner = _render_inline(tok.get('children', []))
        # H1-H3 are handled by the slide splitter, skip them in body rendering
        if level <= 3:
            return ''
        return f'<h{level}>{inner}</h{level}>'

    if t == 'block_code':
        code = tok.get('raw', '')
        info = tok.get('attrs', {}).get('info', '')
        lang = info.strip().split()[0] if info.strip() else ''
        return highlight_code(code, lang)

    if t == 'block_quote':
        return f'<blockquote>{_render_tokens(tok.get("children", []))}</blockquote>'

    if t == 'list':
        ordered = tok.get('attrs', {}).get('ordered', False)
        tag = 'ol' if ordered else 'ul'
        items = []
        for child in tok.get('children', []):
            # list_item children are block_text tokens
            items.append(f'<li>{_render_tokens(child.get("children", []))}</li>')
        return f'<{tag}>{"".join(items)}</{tag}>'

    if t == 'list_item':
        return _render_tokens(tok.get('children', []))

    if t == 'block_text':
        return _render_tokens(tok.get('children', []))

    if t == 'table':
        children = tok.get('children', [])
        rows_html = []
        for child in children:
            ct = child.get('type', '')
            if ct == 'table_head':
                ths = []
                for cell in child.get('children', []):
                    align = cell.get('attrs', {}).get('align', '')
                    align_attr = f' style="text-align:{align}"' if align else ''
                    inner = _render_inline(cell.get('children', []))
                    ths.append(f'<th{align_attr}>{inner}</th>')
                rows_html.append(f'<thead><tr>{"".join(ths)}</tr></thead>')
            elif ct == 'table_body':
                tbody_rows = []
                for row in child.get('children', []):
                    tds = []
                    for cell in row.get('children', []):
                        align = cell.get('attrs', {}).get('align', '')
                        align_attr = f' style="text-align:{align}"' if align else ''
                        inner = _render_inline(cell.get('children', []))
                        tds.append(f'<td{align_attr}>{inner}</td>')
                    tbody_rows.append(f'<tr>{"".join(tds)}</tr>')
                rows_html.append(f'<tbody>{"".join(tbody_rows)}</tbody>')
        return (
            f'<div class="table-container">'
            f'<table>{"".join(rows_html)}</table></div>'
        )

    if t == 'strong':
        return f'<strong>{_render_inline(tok.get("children", []))}</strong>'

    if t == 'emphasis':
        return f'<em>{_render_inline(tok.get("children", []))}</em>'

    if t == 'codespan':
        return f'<code>{html_module.escape(tok.get("raw", ""))}</code>'

    if t == 'link':
        href = tok.get('attrs', {}).get('url', '')
        inner = _render_inline(tok.get('children', []))
        return f'<a href="{html_module.escape(href)}">{inner}</a>'

    if t == 'image':
        # Image attrs use 'url' key in mistune 3.x
        src = tok.get('attrs', {}).get('url', '')
        alt_children = tok.get('children', [])
        alt_text = _render_inline(alt_children) if alt_children else ''
        cls = tok.get('attrs', {}).get('_img_class', '')
        cls_attr = f' class="{cls}"' if cls else ''
        return (
            f'<img{cls_attr} src="{html_module.escape(src)}"'
            f' alt="{html_module.escape(alt_text)}">'
        )

    if t == 'softbreak':
        return '\n'

    if t == 'linebreak':
        return '<br>'

    if t == 'thematic_break':
        return '<hr>'

    if t == 'block_html':
        return tok.get('raw', '')

    if t == 'inline_html':
        return tok.get('raw', '')

    if t == 'strikethrough':
        return f'<del>{_render_inline(tok.get("children", []))}</del>'

    if t == 'block_error':
        return f'<div class="error">{html_module.escape(tok.get("raw", ""))}</div>'

    # Fallback: try raw or children
    raw = tok.get('raw', '')
    if raw:
        return restore_math_in_html(process_color_tags(raw))
    children = tok.get('children', [])
    if children:
        return _render_inline(children)
    return ''


def _render_tokens(tokens):
    """Render a list of AST tokens to HTML."""
    return ''.join(_render_token(t) for t in tokens)


# ---------------------------------------------------------------------------
# Slide Splitting
# ---------------------------------------------------------------------------

def _heading_text(tok):
    """Extract heading text from a heading token's inline children."""
    parts = []
    for child in tok.get('children', []):
        if child.get('type') == 'text':
            parts.append(child.get('raw', ''))
        elif child.get('type') == 'codespan':
            parts.append(child.get('raw', ''))
        elif child.get('type') == 'strong':
            for gc in child.get('children', []):
                parts.append(gc.get('raw', ''))
        elif child.get('type') == 'emphasis':
            for gc in child.get('children', []):
                parts.append(gc.get('raw', ''))
        else:
            parts.append(child.get('raw', ''))
    return ''.join(parts)


def split_into_slides(tokens, filename):
    """Split AST tokens into slides based on H1/H2/H3 headings.

    Returns list of dicts: {heading, type, tokens, h4_count}
    Inserts a TOC slide after each title slide, listing all chapters.
    """
    slides = []
    current = None

    for tok in tokens:
        t = tok.get('type', '')
        if t != 'heading':
            if current is None:
                current = {
                    'heading': filename,
                    'type': 'title',
                    'tokens': [],
                    'h4_count': 0,
                }
            current['tokens'].append(tok)
            continue

        level = tok.get('attrs', {}).get('level', 1)
        heading_text = _heading_text(tok)

        if level == 1:
            if current:
                slides.append(current)
            current = {
                'heading': heading_text,
                'type': 'title',
                'tokens': [],
                'h4_count': 0,
            }
        elif level == 2:
            if current:
                slides.append(current)
            current = {
                'heading': heading_text,
                'type': 'chapter',
                'tokens': [],
                'h4_count': 0,
            }
        elif level == 3:
            if current:
                slides.append(current)
            current = {
                'heading': heading_text,
                'type': 'content',
                'tokens': [],
                'h4_count': 0,
            }
        elif level == 4:
            if current is None:
                current = {
                    'heading': filename,
                    'type': 'title',
                    'tokens': [],
                    'h4_count': 0,
                }
            current['h4_count'] += 1
            current['tokens'].append(tok)
        else:
            if current is None:
                current = {
                    'heading': filename,
                    'type': 'title',
                    'tokens': [],
                    'h4_count': 0,
                }
            current['tokens'].append(tok)

    if current:
        slides.append(current)

    # Insert TOC slides after each title slide
    toc_colors = ['blue', 'red', 'yellow', 'green']
    result = []
    for i, slide in enumerate(slides):
        result.append(slide)
        if slide['type'] == 'title':
            chapters = [
                s['heading'] for s in slides[i + 1:] if s['type'] == 'chapter'
            ]
            if chapters:
                toc_items = []
                for j, ch in enumerate(chapters):
                    color = toc_colors[j % len(toc_colors)]
                    toc_items.append({'heading': ch, 'color': color})
                result.append({
                    'heading': slide['heading'],
                    'type': 'toc',
                    'tokens': [],
                    'h4_count': 0,
                    '_toc_items': toc_items,
                })

    return result


# ---------------------------------------------------------------------------
# Image Processing
# ---------------------------------------------------------------------------

def _process_images(tokens, md_dir, images_dir):
    """Copy local images and set image class attribute on image tokens."""
    for tok in tokens:
        t = tok.get('type', '')
        if t == 'image':
            src = unquote(tok.get('attrs', {}).get('url', ''))
            if not (src.startswith('http://') or src.startswith('https://')):
                img_path = os.path.normpath(os.path.join(md_dir, src))
                if os.path.isfile(img_path):
                    filename = copy_image(img_path, images_dir)
                    cls = get_image_class(img_path)
                    tok['attrs']['url'] = f'../images/{filename}'
                    tok['attrs']['_img_class'] = cls
                else:
                    click.echo(f'  Warning: image not found: {img_path}', err=True)
        elif t == 'paragraph':
            # Images inside paragraphs
            _process_images(tok.get('children', []), md_dir, images_dir)
        elif t == 'block_quote':
            _process_images(tok.get('children', []), md_dir, images_dir)
        elif t in ('list', 'table'):
            for child in tok.get('children', []):
                _process_images([child], md_dir, images_dir)
        elif t in ('list_item', 'block_text', 'table_head', 'table_body',
                    'table_row', 'table_cell'):
            _process_images(tok.get('children', []), md_dir, images_dir)
    return tokens


# ---------------------------------------------------------------------------
# Math Detection
# ---------------------------------------------------------------------------

def _detect_math(tokens):
    """Check if any token contains math placeholders."""
    # Check both raw null bytes and escaped form from str()
    raw = str(tokens)
    return '\x00MATH_' in raw or 'MATH_' in raw and '\\x00MATH_' in raw


# ---------------------------------------------------------------------------
# H4 Multi-Column Body Rendering
# ---------------------------------------------------------------------------

def _render_slide_body(tokens, h4_count):
    """Render body tokens for a content slide, handling H4 multi-column layout."""
    if h4_count < 2 or h4_count > 4:
        return _render_tokens(tokens)

    # Split tokens into groups at H4 boundaries
    groups = []
    current_group = []
    for tok in tokens:
        if tok.get('type') == 'heading' and tok.get('attrs', {}).get('level') == 4:
            if current_group:
                groups.append(current_group)
            current_group = [tok]
        else:
            current_group.append(tok)
    if current_group:
        groups.append(current_group)

    if len(groups) < 2:
        return _render_tokens(tokens)

    # Check if first group starts with H4
    first = groups[0]
    first_is_h4 = (
        first
        and first[0].get('type') == 'heading'
        and first[0].get('attrs', {}).get('level') == 4
    )

    parts = []
    if not first_is_h4:
        # Pre-H4 content rendered normally
        parts.append(_render_tokens(first))
        h4_groups = groups[1:]
    else:
        h4_groups = groups

    n = len(h4_groups)
    if 2 <= n <= 4:
        cols_class = f'h4-cols h4-cols-{n}'
        divs = [f'<div>{_render_tokens(grp)}</div>' for grp in h4_groups]
        parts.append(f'<div class="{cols_class}">{"".join(divs)}</div>')
    else:
        for grp in h4_groups:
            parts.append(_render_tokens(grp))

    return ''.join(parts)


# ---------------------------------------------------------------------------
# Slide Rendering
# ---------------------------------------------------------------------------

def render_slide(slide, page_num, md_dir, images_dir):
    """Render a slide dict into full HTML."""
    slide_type = slide['type']
    heading = slide['heading']
    tokens = slide['tokens']
    h4_count = slide['h4_count']
    has_math = _detect_math(tokens)

    katex_css = KATEX_CSS if has_math else ''
    katex_js = KATEX_JS if has_math else ''

    # Process images (copy local images, detect orientation)
    tokens = _process_images(tokens, md_dir, images_dir)

    if slide_type == 'title':
        # First paragraph becomes subtitle, rest is body
        subtitle_html = ''
        remaining = []
        found_subtitle = False
        for tok in tokens:
            if not found_subtitle and tok.get('type') == 'paragraph':
                subtitle_html = _render_token(tok)
                found_subtitle = True
            else:
                remaining.append(tok)

        body_parts = [f'<h1>{heading}</h1>']
        if subtitle_html:
            # Strip <p> wrapper for subtitle, use slide__subtitle class
            inner = subtitle_html
            if inner.startswith('<p>') and inner.endswith('</p>'):
                inner = inner[3:-4]
            body_parts.append(f'<p class="slide__subtitle">{inner}</p>')
        if remaining:
            body_parts.append(_render_tokens(remaining))
        content = '\n    '.join(body_parts)
        scrollable = bool(remaining)

    elif slide_type == 'toc':
        toc_items = slide.get('_toc_items', [])
        items_html = []
        for idx, item in enumerate(toc_items):
            num = idx + 1
            color = item['color']
            label = html_module.escape(item['heading'])
            items_html.append(
                f'<div class="toc-item toc-item--{color}">'
                f'<span class="toc-num">{num}</span>'
                f'<span class="toc-label">{label}</span>'
                f'</div>'
            )
        content = (
            f'<div class="slide__heading">CONTENTS</div>\n'
            f'    <div class="toc-list">{"".join(items_html)}</div>'
        )
        scrollable = False

    elif slide_type == 'chapter':
        subtitle_html = ''
        remaining = []
        found_subtitle = False
        for tok in tokens:
            if not found_subtitle and tok.get('type') == 'paragraph':
                subtitle_html = _render_token(tok)
                found_subtitle = True
            else:
                remaining.append(tok)

        body_parts = [f'<h2>{heading}</h2>']
        if subtitle_html:
            inner = subtitle_html
            if inner.startswith('<p>') and inner.endswith('</p>'):
                inner = inner[3:-4]
            body_parts.append(f'<p class="slide__chapter-subtitle">{inner}</p>')
        if remaining:
            body_parts.append(f'<div class="slide__body clearfix">{_render_tokens(remaining)}</div>')
        content = '\n    '.join(body_parts)
        scrollable = bool(remaining)

    else:  # content
        body_html = _render_slide_body(tokens, h4_count)
        content = (
            f'<div class="slide__heading">{heading}</div>\n'
            f'    <div class="slide__body clearfix">\n'
            f'      {body_html}\n'
            f'    </div>'
        )
        scrollable = True

    return SLIDE_TEMPLATE.render(
        title=heading,
        type=slide_type,
        content=content,
        page=page_num,
        katex_css=katex_css,
        katex_js=katex_js,
        theme_script=THEME_SCRIPT,
        scrollable=scrollable,
    )


# ---------------------------------------------------------------------------
# Markdown Processing
# ---------------------------------------------------------------------------

def process_markdown_file(filepath):
    """Parse a markdown file into AST tokens (with math protected)."""
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()

    # Fix image URLs with spaces: ![alt](url with spaces) → ![alt](<url with spaces>)
    text = re.sub(
        r'!\[([^\]]*)\]\(([^)]*\s[^)]*)\)',
        lambda m: f'![{m.group(1)}](<{m.group(2)}>)',
        text,
    )

    # Protect math before parsing (skips code spans)
    text = protect_math(text)

    # Convert color tags to HTML before mistune parsing
    # (mistune splits [red]...[/red] across tokens, breaking the pattern)
    text = COLOR_TAG_RE.sub(
        lambda m: f'<span class="tag-{m.group(1)}">{m.group(2)}</span>',
        text
    )

    # Parse with mistune AST mode + table plugin
    md = mistune.create_markdown(renderer='ast')
    md.use(table_plugin)
    tokens = md(text)

    return tokens


# ---------------------------------------------------------------------------
# Main Conversion Logic
# ---------------------------------------------------------------------------

def convert_single(md_path, output_dir, title_override=None):
    """Convert a single markdown file to presentation slides."""
    md_path = os.path.abspath(md_path)
    output_dir = os.path.abspath(output_dir)
    input_dir = os.path.dirname(md_path)

    if not HAS_PIL:
        click.echo(
            'Warning: Pillow not installed. Image orientation detection '
            'will default to landscape. Install with: pip install Pillow',
            err=True,
        )

    slides_dir = os.path.join(output_dir, 'slides')
    images_dir = os.path.join(output_dir, 'images')
    os.makedirs(slides_dir, exist_ok=True)
    os.makedirs(images_dir, exist_ok=True)

    md_name = os.path.splitext(os.path.basename(md_path))[0]
    click.echo(f'Processing: {os.path.basename(md_path)}')
    tokens = process_markdown_file(md_path)
    slides = split_into_slides(tokens, md_name)

    presentation_title = title_override
    if not presentation_title and slides:
        for s in slides:
            if s['type'] == 'title':
                presentation_title = s['heading']
                break
    if not presentation_title:
        presentation_title = md_name

    slide_paths = []
    for i, slide in enumerate(slides):
        html_content = render_slide(slide, i + 1, input_dir, images_dir)
        filename = f'slide-{i:03d}.html'
        filepath = os.path.join(slides_dir, filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)
        slide_paths.append(f'slides/{filename}')

    slides_json = json.dumps(slide_paths, ensure_ascii=False)
    index_html = INDEX_TEMPLATE.render(
        title=presentation_title,
        total=len(slides),
        slides_json=slides_json,
    )
    with open(os.path.join(output_dir, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(index_html)

    # Copy static assets
    script_dir = os.path.dirname(os.path.abspath(__file__))
    for name in ('style.css', 'main.js'):
        src = os.path.join(script_dir, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(output_dir, name))

    click.echo(f'Done: {len(slides)} slides generated in {output_dir}')


def convert(input_dir, output_dir, title_override=None):
    """Convert markdown files in input_dir to presentation slides."""
    input_dir = os.path.abspath(input_dir)
    output_dir = os.path.abspath(output_dir)

    if not os.path.isdir(input_dir):
        click.echo(f'Error: input directory not found: {input_dir}', err=True)
        raise SystemExit(1)

    if not HAS_PIL:
        click.echo(
            'Warning: Pillow not installed. Image orientation detection '
            'will default to landscape. Install with: pip install Pillow',
            err=True,
        )

    # Create output directories
    slides_dir = os.path.join(output_dir, 'slides')
    images_dir = os.path.join(output_dir, 'images')
    os.makedirs(slides_dir, exist_ok=True)
    os.makedirs(images_dir, exist_ok=True)

    # Copy static assets from script's directory
    for asset in ('style.css', 'main.js'):
        src = os.path.join(SCRIPT_DIR, asset)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(output_dir, asset))
        else:
            click.echo(f'Warning: {asset} not found in {SCRIPT_DIR}', err=True)

    # Find and sort markdown files alphabetically
    md_files = sorted(
        f for f in os.listdir(input_dir)
        if f.endswith('.md') and os.path.isfile(os.path.join(input_dir, f))
    )

    if not md_files:
        click.echo(f'No .md files found in {input_dir}', err=True)
        raise SystemExit(1)

    # Process all markdown files
    all_slides = []
    presentation_title = title_override

    for md_file in md_files:
        filepath = os.path.join(input_dir, md_file)
        click.echo(f'Processing: {md_file}')
        tokens = process_markdown_file(filepath)

        filename = os.path.splitext(md_file)[0]
        slides = split_into_slides(tokens, filename)

        if not presentation_title and slides:
            for s in slides:
                if s['type'] == 'title':
                    presentation_title = s['heading']
                    break

        all_slides.extend(slides)

    if not presentation_title:
        presentation_title = os.path.splitext(md_files[0])[0]

    # Render and write slide HTML files
    slide_paths = []
    for i, slide in enumerate(all_slides):
        html_content = render_slide(slide, i + 1, input_dir, images_dir)
        filename = f'slide-{i:03d}.html'
        filepath = os.path.join(slides_dir, filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)
        slide_paths.append(f'slides/{filename}')

    # Generate index.html
    slides_json = json.dumps(slide_paths, ensure_ascii=False)
    index_html = INDEX_TEMPLATE.render(
        title=presentation_title,
        total=len(all_slides),
        slides_json=slides_json,
    )
    with open(os.path.join(output_dir, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(index_html)

    # Copy static assets
    script_dir = os.path.dirname(os.path.abspath(__file__))
    for name in ('style.css', 'main.js'):
        src = os.path.join(script_dir, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(output_dir, name))

    click.echo(f'Done: {len(all_slides)} slides generated in {output_dir}')


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

@click.command()
@click.argument('md_path', type=click.Path(exists=True))
@click.option('--title', default=None, help='Override presentation title')
def main(md_path, title):
    """Convert a Markdown file into an HTML presentation.

    MD_PATH is the path to a .md file. Output is generated in a
    subfolder with the same name (without .md extension) in the
    same directory.
    """
    md_path = os.path.abspath(md_path)

    if os.path.isfile(md_path) and md_path.endswith('.md'):
        md_dir = os.path.dirname(md_path)
        md_name = os.path.splitext(os.path.basename(md_path))[0]
        output_dir = os.path.join(md_dir, md_name)
        # Process single file: temporarily create a directory with just this file
        convert_single(md_path, output_dir, title)
    elif os.path.isdir(md_path):
        # Legacy: directory mode
        output_dir = os.path.join(md_path, 'output')
        convert(md_path, output_dir, title)
    else:
        click.echo('Error: provide a .md file or directory', err=True)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
