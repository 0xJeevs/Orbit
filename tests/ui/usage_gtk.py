"""Exercise the Usage panel on a GTK display without fetching quotas."""
import pathlib
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / 'src'))
from orbit.usage_panel import Gtk, UsagePanel  # noqa: E402


class UsagePanelTest(unittest.TestCase):
    def test_inline_eyes_follow_selection_hover_and_keyboard_focus(self):
        select = Mock()
        panel = UsagePanel(select, Mock())
        limits = {'codex': [{'label': 'Session', 'remaining': 63, 'reset': 60000},
                            {'label': 'Weekly', 'remaining': 41}]}
        panel.update_limits(limits, {'provider': 'codex', 'label': 'Session'}, 0, False)
        card = panel.cards.get_first_child()
        heading = card.get_first_child()
        self.assertEqual(heading.get_label(), 'Codex')
        self.assertEqual(panel.countdowns[0][0].get_label(), '1m')
        for name, item, selected in [('Session', heading.get_next_sibling(), True),
                                      ('Weekly', card.get_last_child(), False)]:
            with self.subTest(limit=name):
                self.assertIsInstance(item.get_last_child(), Gtk.ProgressBar)
                amount = item.get_first_child().get_last_child()
                self.assertTrue(amount.has_css_class('usage-value'))
                eye = amount.get_prev_sibling()
                self.assertTrue(eye.has_css_class('usage-eye'))
                self.assertEqual(eye.get_child().get_visible(), selected)
                for state in (Gtk.StateFlags.PRELIGHT, Gtk.StateFlags.FOCUS_VISIBLE):
                    item.set_state_flags(state, False)
                    self.assertTrue(eye.get_child().get_visible())
                    item.unset_state_flags(state)
                    self.assertEqual(eye.get_child().get_visible(), selected)
                eye.emit('clicked')
                select.assert_called_with('codex', name, not selected)


if __name__ == '__main__':
    unittest.main()
