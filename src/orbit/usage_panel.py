"""Compact remaining-quota panel for the desktop toolbar."""
import json
import re
import time

import gi

gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, Pango  # noqa: E402

from .paths import ROOT  # noqa: E402

ICONS = ROOT / 'assets/icons/ui'
PROVIDERS = {'codex': 'Codex', 'claude': 'Claude', 'antigravity': 'Antigravity'}
USAGE_COLORS = {'codex': '#ffffff', 'claude': '#ff9b56', 'antigravity': '#8bdba4'}


def _usage_label(label):
    """Shorten provider quota names for the usage panel."""
    label = re.sub(r'^(gemini|3p)-(5h|weekly)$', lambda m: ('Gemini' if m[1] == 'gemini' else 'Claude / GPT') + ' · ' + ('Week' if m[2] == 'weekly' else '5h'), label)
    for old, new in (('Gemini Models', 'Gemini'), ('Claude and GPT models', 'Claude / GPT'), ('Five Hour Limit Remaining', '5h'), ('Weekly Limit Remaining', 'Week')):
        label = label.replace(old, new)
    return {'Session': '5 hours'}.get(label, label)


def _countdown(reset, now):
    minutes = max(1, int((reset - now + 59999) // 60000))
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    return f'{days}d {hours}h' if days else f'{hours}h {minutes}m' if hours else f'{minutes}m'


def _icon(name):
    return Gtk.Image.new_from_file(str(ICONS / (name + '.svg')))


class UsagePanel(Gtk.Box):
    def __init__(self, select, refresh):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=['usage-panel'])
        self.select = select
        self.signature = None
        self.countdowns = []
        header = Gtk.Box(css_classes=['panel-header'])
        header.append(Gtk.Label(label='Usage remaining', hexpand=True, xalign=0, css_classes=['panel-title']))
        self.refresh = Gtk.Button(child=_icon('refresh'), tooltip_text='Refresh usage', css_classes=['usage-refresh'])
        self.refresh.connect('clicked', lambda *_: refresh())
        header.append(self.refresh)
        self.append(header)
        self.empty = Gtk.Label(xalign=0, css_classes=['usage-info'], visible=False)
        self.append(self.empty)
        self.cards = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.append(self.cards)

    def update_limits(self, groups, selected, now, refreshing):
        self.refresh.set_sensitive(not refreshing)
        self.empty.set_visible(not groups)
        if not groups:
            self.empty.set_label('Checking limits…' if refreshing else 'No recent limits. Try refreshing.')
        signature = json.dumps([groups, selected])
        if self.signature != signature:
            self.signature = signature
            self.countdowns.clear()
            while child := self.cards.get_first_child():
                self.cards.remove(child)
            for provider, windows in groups.items():
                card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['usage-card', provider])
                card.append(Gtk.Label(label=PROVIDERS[provider], xalign=0, css_classes=['usage-heading']))
                for window in windows:
                    pinned = selected == {'provider': provider, 'label': window['label']}
                    card.append(self._limit(provider, window, pinned))
                self.cards.append(card)
        for label, reset in self.countdowns:
            text = _countdown(reset, now)
            if label.get_label() != text:
                label.set_label(text)
                label.update_property([Gtk.AccessibleProperty.LABEL], ['Resets in ' + text])

    def _limit(self, provider, window, pinned):
        name, amount, reset = window['label'], window['remaining'], window.get('reset')
        item = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5, css_classes=['usage-item'])
        row = Gtk.Box(css_classes=['usage-row'])
        details = Gtk.Box(spacing=9, hexpand=True, halign=Gtk.Align.START)
        label = Gtk.Label(label=_usage_label(name), xalign=0, ellipsize=Pango.EllipsizeMode.END)
        label.set_tooltip_text(name)
        details.append(label)
        if reset is not None:
            clock = Gtk.Box(spacing=4, css_classes=['usage-reset'])
            clock.set_tooltip_text('Resets ' + time.strftime('%a %d %b, %H:%M', time.localtime(reset / 1000)))
            timer = Gtk.Label()
            clock.append(_icon('clock'))
            clock.append(timer)
            self.countdowns.append((timer, reset))
            details.append(clock)
        row.append(details)
        action = 'Remove from collapsed bar' if pinned else 'Show on collapsed bar'
        icon = _icon('eye-on' if pinned else 'eye')
        eye = Gtk.Button(child=icon, tooltip_text=action,
                         valign=Gtk.Align.CENTER, css_classes=['usage-eye'] + (['selected'] if pinned else []))
        eye.update_property([Gtk.AccessibleProperty.LABEL], [f'{action} · {PROVIDERS[provider]} · {name}'])
        eye.connect('clicked', lambda *_: self.select(provider, name, not pinned))
        if not pinned:
            # Collapse the image while keeping the button in the keyboard focus order.
            def reveal(widget, _previous):
                show = widget.get_state_flags() & (Gtk.StateFlags.PRELIGHT | Gtk.StateFlags.FOCUS_VISIBLE)
                icon.set_visible(bool(show))

            icon.set_visible(False)
            item.connect('state-flags-changed', reveal)
        row.append(eye)
        row.append(Gtk.Label(label=f'{amount:g}%', css_classes=['usage-value'], xalign=1))
        item.append(row)
        meter = Gtk.ProgressBar(fraction=amount / 100)
        meter.update_property([Gtk.AccessibleProperty.LABEL], [name + ' remaining'])
        item.append(meter)
        return item
