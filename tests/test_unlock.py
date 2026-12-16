import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from vault import Vault  # noqa: E402

try:
    import tkinter
    tkinter.Tk().destroy()
    HAVE_DISPLAY = True
except Exception:
    HAVE_DISPLAY = False


@unittest.skipUnless(HAVE_DISPLAY, "needs tkinter and a display (on Linux try: xvfb-run python3 -m unittest)")
class UnlockFlowTests(unittest.TestCase):
    def setUp(self):
        import gui
        self.gui = gui
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "vault.bin")
        self.saved_path = gui.VAULT_PATH
        self.saved_dialog = gui.UnlockDialog
        gui.VAULT_PATH = self.path

    def tearDown(self):
        self.gui.VAULT_PATH = self.saved_path
        self.gui.UnlockDialog = self.saved_dialog
        self.tmp.cleanup()

    def test_wrong_then_right_master_password_unlocks(self):
        Vault.create(self.path, "master-password")
        outer = self

        class ScriptedDialog(self.saved_dialog):
            """Types a wrong password, then the right one, the way a user would."""
            def __init__(self, parent, creating):
                super().__init__(parent, creating)
                self.after(300, lambda: self._type("wrong-one"))

            def _type(self, password):
                self.pw1.delete(0, "end")
                self.pw1.insert(0, password)
                self.submit()
                if password == "wrong-one":
                    self.after(300, lambda: self._type("master-password"))
                    outer.assertIn("attempt", self.message.cget("text"))

        self.gui.UnlockDialog = ScriptedDialog
        app = self.gui.App()
        try:
            self.assertIsNotNone(app.vault, "unlock did not succeed")
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
