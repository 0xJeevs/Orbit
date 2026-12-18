"""Quick notes, with a local Markdown editor and preview."""
import gi

gi.require_version('Gdk', '4.0')
gi.require_version('Gtk', '4.0')
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

from .note_attachments import NoteAttachments  # noqa: E402
from .note_images import thumbnail  # noqa: E402
from .note_store import new_note, read_book, save_book  # noqa: E402
from .paths import ROOT, STATE_DIR  # noqa: E402


def _icon_button(icon, label, callback):
    image = Gtk.Image.new_from_file(str(ROOT / 'assets/icons/ui' / (icon + '.svg')))
    button = Gtk.Button(child=image, tooltip_text=label, css_classes=['note-icon'])
    button.update_property([Gtk.AccessibleProperty.LABEL], [label])
    button.connect('clicked', lambda _: callback())
    return button


def _title_label(text=''):
    return Gtk.Label(label=text, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END, max_width_chars=1)


def _preview_buffer(px):
    buffer = Gtk.TextBuffer(enable_undo=False)
    buffer.create_tag('title', scale=1.4, weight=700)
    buffer.create_tag('heading', scale=1.18, weight=650)
    buffer.create_tag('bold', weight=700)
    buffer.create_tag('italic', style=Pango.Style.ITALIC)
    buffer.create_tag('strike', strikethrough=True)
    buffer.create_tag('quote', foreground='#bcb6bb')
    buffer.create_tag('link', foreground='#a4dfc6')
    buffer.create_tag('marker', foreground='#a4dfc6', weight=600)
    buffer.create_tag('code', family='monospace', foreground='#ffcb9d', background='#383234')
    buffer.create_tag('task-body', rise=px(5) * Pango.SCALE)
    buffer.create_tag('completed', foreground='#aaa4a8', strikethrough=True)
    return buffer


class NotesPanel(Gtk.Box):
    def __init__(self, px):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=['notes-panel'])
        self.px = px
        self.document_id = object()
        self.path = STATE_DIR / 'quick-notes.json'
        self.book = None
        self.dirty = self.loading = False
        self.timer = None
        self.view = 'edit'
        self.header = Gtk.Box(spacing=4, css_classes=['panel-header'], sensitive=False)
        self.title = _title_label('Quick notes')
        self.title.add_css_class('panel-title')
        self.arrow = Gtk.Label(label='▾', css_classes=['note-arrow'])
        title_box = Gtk.Box(spacing=5)
        title_box.append(self.title)
        title_box.append(self.arrow)
        self.picker = Gtk.Button(child=title_box, css_classes=['note-picker'], tooltip_text='Switch notes')
        self.picker.connect('clicked', lambda _: self._list())
        self.rename = _icon_button('rename-note', 'Rename note', self._rename)
        self.new = _icon_button('add-note', 'New note', self._create)
        self.trash = _icon_button('delete-note', 'Delete note', lambda: self._confirm(True))
        for widget in (self.picker, self.rename, self.new, self.trash):
            self.header.append(widget)
        self.top = Gtk.Stack()
        self.top.add_named(self.header, 'title')
        rename_bar = Gtk.Box(spacing=4, css_classes=['panel-header'])
        self.name_input = Gtk.Entry(hexpand=True, width_chars=1, placeholder_text='Note name',
                                    css_classes=['note-name'])
        self.name_input.update_property([Gtk.AccessibleProperty.LABEL], ['Note name'])
        self.name_input.connect('activate', lambda _: self._finish_rename(True))
        self.cancel_name = _icon_button('cancel-title', 'Cancel rename', lambda: self._finish_rename(False))
        self.accept_name = _icon_button('save-title', 'Save name', lambda: self._finish_rename(True))
        self.name_input.connect('changed', lambda field: self.accept_name.set_sensitive(bool(field.get_text().strip())))
        for widget in (self.name_input, self.cancel_name, self.accept_name):
            rename_bar.append(widget)
        self.top.add_named(rename_bar, 'rename')
        self.append(self.top)

        self.pages = Gtk.Stack(css_classes=['notes-paper'])
        self.editor = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False,
                                   pixels_below_lines=px(4), editable=False)
        self.editor.update_property([Gtk.AccessibleProperty.LABEL], ['Quick notes'])
        self.buffer = self.editor.get_buffer()
        self.buffer.connect('changed', self._changed)
        keys = Gtk.EventControllerKey()
        keys.connect('key-pressed', self._key)
        self.add_controller(keys)
        self.preview = Gtk.TextView(buffer=_preview_buffer(px), wrap_mode=Gtk.WrapMode.WORD_CHAR,
                                    editable=False, cursor_visible=False, pixels_below_lines=px(3))
        self.checks = []
        self.items = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.placeholder = Gtk.Label(label='Start a note in Markdown…', css_classes=['notes-placeholder'],
                                     halign=Gtk.Align.START, valign=Gtk.Align.START, can_target=False)
        for name, widget in (('edit', self.editor), ('preview', self.preview), ('list', self.items)):
            scroll = Gtk.ScrolledWindow(child=widget, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                        min_content_height=px(175))
            if name == 'edit':
                scroll = Gtk.Overlay(child=scroll)
                scroll.add_overlay(self.placeholder)
            self.pages.add_named(scroll, name)
        self.append(self.pages)

        self.footer = Gtk.Stack()
        row = Gtk.Box()
        self.tabs = Gtk.Box(css_classes=['note-tabs'], sensitive=False)
        self.edit_tab = Gtk.Button(label='Edit')
        self.preview_tab = Gtk.Button(label='Preview', tooltip_text='Preview Markdown')
        self.edit_tab.connect('clicked', lambda _: self._view('edit'))
        self.preview_tab.connect('clicked', lambda _: self._view('preview'))
        self.tabs.append(self.edit_tab)
        self.tabs.append(self.preview_tab)
        row.append(self.tabs)
        self.attachments = NoteAttachments(self)
        self.image_error = Gtk.Label(label='Image unavailable', visible=False, css_classes=['note-error'])
        row.append(self.image_error)
        self.status = Gtk.Button(css_classes=['notes-status'], visible=False, hexpand=True, halign=Gtk.Align.END)
        self.status.connect('clicked', self._retry)
        row.append(self.status)
        self.attach = _icon_button('image', 'Add images · drop or paste with Ctrl+V', self.attachments.choose)
        self.attach.set_hexpand(True)
        self.attach.set_halign(Gtk.Align.END)
        self.attach.set_sensitive(False)
        row.append(self.attach)
        self.footer.add_named(row, 'status')
        confirm = Gtk.Box(spacing=6)
        confirm.append(Gtk.Label(label='Delete this note?', hexpand=True, xalign=0))
        self.cancel = Gtk.Button(label='Cancel', css_classes=['note-cancel'])
        self.delete = Gtk.Button(label='Delete', css_classes=['note-delete'])
        self.cancel.connect('clicked', lambda _: self._confirm(False))
        self.delete.connect('clicked', lambda _: self._delete())
        confirm.append(self.cancel)
        confirm.append(self.delete)
        self.footer.add_named(confirm, 'confirm')
        self.append(self.footer)

    def _set_retry(self, text=''):
        self.status.set_label(text)
        self.status.set_visible(bool(text))

    def open(self):
        if self.book is None:
            try:
                self.book = read_book(self.path)
            except (OSError, ValueError):
                self.placeholder.set_visible(False)
                self._set_retry('Retry loading')
                return
            self.header.set_sensitive(True)
            self.tabs.set_sensitive(True)
            self._set_retry()
            self._load('edit')
        else:
            self._view(self.view)

    def close(self):
        if self.top.get_visible_child_name() == 'rename':
            self._finish_rename(bool(self.name_input.get_text().strip()), focus=False)
        self.flush()
        if self.book is not None:
            self._confirm(False, focus=False)
            self.pages.set_visible_child_name(self.view)

    def _retry(self, _button):
        if self.book is None:
            self.open()
        else:
            self.flush()

    def _key(self, _controller, key, _code, state):
        if key == Gdk.KEY_F2 and self.rename.is_sensitive() and self.top.get_visible_child_name() == 'title':
            self._rename()
            return True
        if key == Gdk.KEY_Escape:
            if self.top.get_visible_child_name() == 'rename':
                self._finish_rename(False)
                return True
            if self.footer.get_visible_child_name() == 'confirm':
                self._confirm(False)
                return True
            if self.pages.get_visible_child_name() == 'list':
                self._view(self.view)
                return True
        if key == Gdk.KEY_s and state & Gdk.ModifierType.CONTROL_MASK:
            if self.top.get_visible_child_name() == 'rename':
                self._finish_rename(True)
            self.flush()
            return True
        return False

    def _load(self, view):
        self.document_id = object()
        notes = self.book['notes']
        text = notes[self.book['active']]['text'] if notes else ''
        self.loading = True
        self.buffer.set_text(text)
        self.buffer.place_cursor(self.buffer.get_end_iter())
        self.loading = False
        self.placeholder.set_visible(not text)
        self._view(view)

    def _header(self):
        notes, index = self.book['notes'], self.book['active']
        listing = self.pages.get_visible_child_name() == 'list'
        label = notes[index]['title'] if notes else 'Quick notes'
        self.title.set_label(f'All notes ({len(notes)})' if listing else label)
        self.picker.set_sensitive(bool(notes))
        self.picker.set_tooltip_text('Switch notes' if not listing else 'Back to note')
        self.arrow.set_label('▴' if listing else '▾')
        self.arrow.set_visible(bool(notes))
        self.attach.set_sensitive(not listing)
        self.rename.set_sensitive(bool(notes) and not listing)
        self.trash.set_sensitive(bool(notes) and not listing)
        self.preview_tab.set_sensitive(bool(notes))

    def _view(self, view):
        self.view = view
        self.pages.set_visible_child_name(view)
        self._header()
        for button, name in ((self.edit_tab, 'edit'), (self.preview_tab, 'preview')):
            if view == name:
                button.add_css_class('selected')
            else:
                button.remove_css_class('selected')
            button.update_state([Gtk.AccessibleState.PRESSED], [int(view == name)])
        if view == 'preview':
            buffer = self.preview.get_buffer()
            self.checks.clear()
            buffer.set_text('')
            try:
                from .note_markdown import preview
                runs = preview(self.book['notes'][self.book['active']]['text'])
            except ImportError:
                runs = [('Install python-markdown-it-py to preview Markdown.', ['quote'])]
            for text, tags in runs or [('Nothing to preview yet', ['quote'])]:
                if 'task' in tags:
                    self._insert_task(buffer, text)
                else:
                    self._insert_run(buffer, text, tags)
            buffer.place_cursor(buffer.get_start_iter())
            self.preview.scroll_to_iter(buffer.get_start_iter(), 0, True, 0, 0)
        self._confirm(False)

    def _insert_run(self, buffer, text, tags):
        if 'image' in tags:
            image = thumbnail(self.path.parent, text['src'], self.px(282), self.px(240))
            if image:
                buffer.insert_paintable(buffer.get_end_iter(), image)
                return
            text, tags = text['alt'] + ' (missing)', ['quote']
        buffer.insert_with_tags_by_name(buffer.get_end_iter(), text, *tags)

    def _insert_task(self, buffer, task):
        check = Gtk.CheckButton(active=task['checked'], css_classes=['note-task'], cursor=Gdk.Cursor.new_from_name('pointer'))
        label = ''.join(text['alt'] if 'image' in tags else text for text, tags in task['runs']) or 'Task'
        check.update_property([Gtk.AccessibleProperty.LABEL], [label])
        anchor = buffer.create_child_anchor(buffer.get_end_iter())
        self.preview.add_child_at_anchor(check, anchor)
        self.checks.append(check)
        buffer.insert(buffer.get_end_iter(), '  ')
        start = buffer.get_char_count()
        for text, tags in task['runs']:
            self._insert_run(buffer, text, tags)
        end = buffer.get_char_count()
        buffer.apply_tag_by_name('task-body', buffer.get_iter_at_offset(start), buffer.get_end_iter())

        def style(active):
            apply = buffer.apply_tag_by_name if active else buffer.remove_tag_by_name
            apply('completed', buffer.get_iter_at_offset(start), buffer.get_iter_at_offset(end))

        def toggle(button):
            if anchor.get_deleted():
                return
            ok, pos = self.buffer.get_iter_at_line_offset(task['line'], task['column'])
            if not ok or pos.get_char() not in (' ', 'x', 'X'):
                return
            after = pos.copy()
            after.forward_char()
            self.buffer.begin_user_action()
            self.buffer.delete(pos, after)
            self.buffer.insert(pos, 'x' if button.get_active() else ' ')
            self.buffer.end_user_action()
            style(button.get_active())

        style(check.get_active())
        check.connect('toggled', toggle)

    def _rename(self):
        self.top.set_visible_child_name('rename')
        self.name_input.set_text(self.book['notes'][self.book['active']]['title'])
        self.pages.set_sensitive(False)
        self.footer.set_sensitive(False)
        self.name_input.grab_focus()
        self.name_input.select_region(0, -1)

    def _finish_rename(self, save, focus=True):
        if save:
            name = self.name_input.get_text().strip()
            if not name:
                return
            self.book['notes'][self.book['active']]['title'] = name
            self.dirty = True
            self.flush()
            self._header()
        self.top.set_visible_child_name('title')
        self.pages.set_sensitive(True)
        self.footer.set_sensitive(True)
        if focus:
            (self.editor if self.view == 'edit' else self.preview).grab_focus()

    def _list(self):
        if not self.book or not self.book['notes']:
            return
        if self.pages.get_visible_child_name() == 'list':
            self._view(self.view)
            return
        while child := self.items.get_first_child():
            self.items.remove(child)
        for i, note in enumerate(self.book['notes']):
            active = i == self.book['active']
            box = Gtk.Box(spacing=8)
            box.append(_title_label(note['title']))
            if active:
                box.append(Gtk.Label(label='✓'))
            item = Gtk.Button(child=box, css_classes=['note-item'] + (['selected'] if active else []))
            item.set_tooltip_text(note['text'].strip()[:180] or note['title'])
            item.connect('clicked', lambda _, index=i: self._select(index))
            self.items.append(item)
            if active:
                selected = item
        self.pages.set_visible_child_name('list')
        self._header()
        selected.grab_focus()

    def _select(self, index):
        if self.book['active'] == index:
            self._view(self.view)
            return
        self.book['active'] = index
        self._commit(self.view)

    def _create(self):
        self.book['notes'].insert(0, new_note(self.book['notes']))
        self.book['active'] = 0
        self._commit('edit')

    def _confirm(self, deleting, focus=True):
        self.footer.set_visible_child_name('confirm' if deleting else 'status')
        self.header.set_sensitive(not deleting)
        self.editor.set_editable(not deleting)
        self.preview.set_sensitive(not deleting)
        if focus:
            target = self.editor if self.view == 'edit' else self.preview
            (self.cancel if deleting else target).grab_focus()

    def _delete(self):
        if self.footer.get_visible_child_name() != 'confirm':
            return
        self.book['notes'].pop(self.book['active'])
        self.book['active'] = min(self.book['active'], max(0, len(self.book['notes']) - 1))
        self._commit('edit')

    def _commit(self, view):
        self.dirty = True
        self.flush()
        self._load(view)

    def _changed(self, buffer):
        if self.loading or self.book is None:
            return
        text = buffer.get_text(*buffer.get_bounds(), True)
        if not self.book['notes']:
            self.book['notes'].append(new_note([]))
            self._header()
        self.book['notes'][self.book['active']]['text'] = text
        self.placeholder.set_visible(not text)
        self.dirty = True
        if self.timer:
            GLib.source_remove(self.timer)
        self.timer = GLib.timeout_add(300, self._autosave)

    def _autosave(self):
        self.timer = None
        self.flush()
        return False

    def flush(self):
        if not self.dirty:
            return
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        try:
            save_book(self.path, self.book)
        except (OSError, GLib.Error):
            self._set_retry('Retry saving')
            return
        self.dirty = False
        self._set_retry()
