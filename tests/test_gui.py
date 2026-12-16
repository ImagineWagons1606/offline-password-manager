import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from vault import Entry, Vault  # noqa: E402

try:
    import tkinter
    tkinter.Tk().destroy()
    HAVE_DISPLAY = True
except Exception:
    HAVE_DISPLAY = False


@unittest.skipUnless(HAVE_DISPLAY, "needs tkinter and a display (on Linux try: xvfb-run python3 -m unittest)")
class GuiTests(unittest.TestCase):
    def setUp(self):
        import gui
        self.gui = gui
        self.tmp = tempfile.TemporaryDirectory()
        vault = Vault.create(os.path.join(self.tmp.name, "vault.bin"), "master-password")
        vault.add(Entry("GitHub", "dev@example.com", "hunter2", ["work"], "code hosting"))
        vault.add(Entry("GitLab", "dev2@example.com", "pw2", ["personal"]))
        vault.add(Entry("Netflix", "family", "pw3", ["personal"], "shared TV"))
        self.app = gui.App(vault=vault)
        self.app.update_idletasks()

    def tearDown(self):
        self.app.destroy()
        self.tmp.cleanup()

    def visible_names(self):
        return [self.app.tree.item(i, "values")[0] for i in self.app.tree.get_children()]

    def test_lists_all_entries(self):
        self.assertEqual(self.visible_names(), ["GitHub", "GitLab", "Netflix"])

    def test_search_filters_list(self):
        self.app.search_var.set("git")
        self.assertEqual(self.visible_names(), ["GitHub", "GitLab"])

    def test_tag_filter_combines_with_search(self):
        self.app.tag_var.set("personal")
        self.app.refresh()
        self.assertEqual(self.visible_names(), ["GitLab", "Netflix"])
        self.app.search_var.set("shared")
        self.assertEqual(self.visible_names(), ["Netflix"])

    def test_selected_password_is_masked_until_revealed(self):
        self.app.tree.selection_set("github")
        self.app._on_select()
        self.assertEqual(self.app.pass_lbl.cget("text"), self.gui.MASK)
        self.app.reveal_var.set(True)
        self.app._update_password_label()
        self.assertEqual(self.app.pass_lbl.cget("text"), "hunter2")

    def test_details_are_disabled_without_selection(self):
        self.app.tree.selection_remove(self.app.tree.selection())
        self.app._on_select()
        self.assertEqual(self.app.name_lbl.cget("text"), "Select an entry")
        self.assertIn("disabled", self.app.copy_pass_btn.state())


if __name__ == "__main__":
    unittest.main()
