"""The same versioned, private notebook is used by both desktop builds."""
import json
import re

from gi.repository import GLib


def _import_note(text):
    # Freeze the old display name once, without removing any of the Markdown.
    first = text.lstrip().partition('\n')[0].strip()
    title = re.sub(r'^#{1,6}\s+', '', first) or 'Untitled note'
    return {'title': title, 'text': text}


def new_note(notes):
    used = {note['title'] for note in notes}
    name = 'Untitled note'
    n = 2
    while name in used:
        name = f'Untitled note {n}'
        n += 1
    return {'title': name, 'text': ''}


def read_book(path):
    try:
        book = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        # A saved notebook always takes precedence over the original scratchpad.
        try:
            text = path.with_suffix('.txt').read_text(encoding='utf-8')
        except FileNotFoundError:
            text = ''
        book = {'version': 1, 'notes': [text] if text else [], 'active': 0}
    if not isinstance(book, dict) or book.get('version') not in (1, 2):
        raise ValueError('Unknown notebook format')
    notes, active = book.get('notes'), book.get('active')
    if (not isinstance(notes, list) or type(active) is not int
            or not 0 <= active < max(1, len(notes))):
        raise ValueError('Invalid notebook')
    if book['version'] == 1 and all(isinstance(text, str) for text in notes):
        return {'version': 2, 'active': active, 'notes': [_import_note(text) for text in notes]}
    if book['version'] != 2 or not all(
            isinstance(note, dict) and isinstance(note.get('text'), str)
            and isinstance(note.get('title'), str) and note['title'].strip() for note in notes):
        raise ValueError('Invalid note')
    return book


def save_book(path, book):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(book, ensure_ascii=False).encode('utf-8')
    GLib.file_set_contents_full(str(path), data, GLib.FileSetContentsFlags.CONSISTENT, 0o600)
