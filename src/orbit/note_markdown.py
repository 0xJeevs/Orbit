"""Parse Markdown into GTK text runs without loading HTML or remote content."""
import re

from markdown_it import MarkdownIt

PARSER = MarkdownIt('commonmark', {'html': False}).enable(['strikethrough', 'table'])
INLINE = {'em': 'italic', 'strong': 'bold', 's': 'strike'}
TASK = re.compile(r'^\[([ xX])\](?:[ \t]+|$)')


def preview(source):
    runs = []
    lines = re.split(r'\r\n?|\n', source)
    lists = []
    quotes = 0
    heading = marker = ''
    row = None
    header = False

    def add(text, *tags):
        if text:
            runs.append((text, [tag for tag in tags if tag]))

    def start():
        nonlocal marker
        if runs:
            add('\n' if lists or quotes or row is not None else '\n\n')
        if quotes:
            add('▎' * quotes + ' ', 'quote')
        if lists:
            add('   ' * (len(lists) - 1))
        if marker:
            add(marker + '  ', 'marker')
            marker = ''

    for token in PARSER.parse(source):
        kind = token.type
        if kind == 'heading_open':
            heading = 'title' if token.tag == 'h1' else 'heading'
        elif kind == 'heading_close':
            heading = ''
        elif kind == 'blockquote_open':
            quotes += 1
        elif kind == 'blockquote_close':
            quotes -= 1
        elif kind == 'ordered_list_open':
            lists.append(int(token.attrGet('start') or 1))
        elif kind == 'bullet_list_open':
            lists.append(None)
        elif kind in ('bullet_list_close', 'ordered_list_close'):
            lists.pop()
        elif kind == 'list_item_open':
            marker = '•'
            if lists[-1] is not None:
                marker = str(lists[-1]) + '.'
                lists[-1] += 1
        elif kind in ('fence', 'code_block', 'hr'):
            start()
            if kind == 'hr':
                add('─' * 24, 'quote')
            else:
                add(token.content.removesuffix('\n'), 'code')
        elif kind == 'tr_open':
            row = 0
        elif kind == 'tr_close':
            row = None
        elif kind in ('th_open', 'td_open'):
            header = kind == 'th_open'
        elif kind == 'inline':
            children = token.children or []
            # Match raw Markdown as well as parsed text. Escaped brackets,
            # code and links must never become interactive tasks.
            task = None
            if marker and token.map and children and children[0].type == 'text' and TASK.match(token.content):
                task = TASK.match(children[0].content)
                if task:
                    line = token.map[0]
                    column = lines[line].index(token.content[:3]) + 1
                    marker = ''
            if row:
                add('   │   ', 'quote')
            else:
                start()
            if row is not None:
                row += 1
            start_index = len(runs)
            styles = [heading, 'quote' if quotes else '', 'bold' if header and row else '']
            for i, item in enumerate(children):
                name = item.type
                if name == 'text':
                    add(item.content[task.end():] if i == 0 and task else item.content, *styles)
                elif name in ('softbreak', 'hardbreak'):
                    add('\n')
                elif name == 'code_inline':
                    add(item.content, *styles, 'code')
                elif name == 'image':
                    src = item.attrGet('src') or ''
                    if re.fullmatch(r'images/[a-f0-9]{24}\.png', src):
                        runs.append(({'src': src, 'alt': item.content or 'Image'}, ['image']))
                    else:
                        add(item.content or 'Image', 'italic')
                elif name == 'link_open':
                    url = item.attrGet('href')
                    link_start = len(runs)
                    styles.append('link')
                elif name == 'link_close':
                    styles.pop()
                    if url and url != ''.join(text for text, _ in runs[link_start:] if isinstance(text, str)):
                        add(' (' + url + ')', 'quote')
                elif name.endswith('_open') and name[:-5] in INLINE:
                    styles.append(INLINE[name[:-5]])
                elif name.endswith('_close') and name[:-6] in INLINE:
                    styles.pop()
            if task:
                # Keep the item's rich text together so checking it can update
                # its styling without rebuilding the preview or losing focus.
                item = {'line': line, 'column': column, 'checked': task[1] != ' ',
                        'runs': runs[start_index:]}
                runs[start_index:] = [(item, ['task'])]
    return runs
