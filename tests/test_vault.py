import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from vault import DuplicateEntry, Entry, Vault, WrongPassword, generate_password  # noqa: E402


class VaultTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "vault.bin")

    def tearDown(self):
        self.tmp.cleanup()

    def test_entries_survive_reopening(self):
        v = Vault.create(self.path, "correct horse battery")
        v.add(Entry("GitHub", "me@example.com", "s3cret!pass", ["work"], "main account"))
        reopened = Vault.open(self.path, "correct horse battery")
        entry = reopened.find("github")
        self.assertIsNotNone(entry)
        self.assertEqual(entry.password, "s3cret!pass")
        self.assertEqual(entry.tags, ["work"])

    def test_wrong_master_password_is_rejected(self):
        Vault.create(self.path, "right password")
        with self.assertRaises(WrongPassword):
            Vault.open(self.path, "wrong password")

    def test_file_contains_no_plaintext(self):
        v = Vault.create(self.path, "master-password")
        v.add(Entry("Bank", "alice", "plain-text-marker-123"))
        with open(self.path, "rb") as f:
            data = f.read()
        self.assertNotIn(b"plain-text-marker-123", data)
        self.assertNotIn(b"Bank", data)
        self.assertNotIn(b"alice", data)

    def test_search_and_tag_filter(self):
        v = Vault.create(self.path, "master-password")
        v.add(Entry("GitHub", "dev", "p1", ["work"]))
        v.add(Entry("Netflix", "family", "p2", ["home"], "shared TV"))
        self.assertEqual([e.name for e in v.search("work")], ["GitHub"])
        self.assertEqual([e.name for e in v.search("shared")], ["Netflix"])
        self.assertEqual(v.search("p2"), [])  # passwords are not searchable
        self.assertEqual([e.name for e in v.filter_by_tag("HOME")], ["Netflix"])

    def test_entries_are_sorted_and_unique(self):
        v = Vault.create(self.path, "master-password")
        v.add(Entry("zeta"))
        v.add(Entry("Alpha"))
        self.assertEqual([e.name for e in v.entries], ["Alpha", "zeta"])
        with self.assertRaises(DuplicateEntry):
            v.add(Entry("ALPHA"))

    def test_delete_is_saved(self):
        v = Vault.create(self.path, "master-password")
        v.add(Entry("temp"))
        self.assertTrue(v.delete("TEMP"))
        self.assertFalse(v.delete("temp"))
        self.assertEqual(len(Vault.open(self.path, "master-password").entries), 0)

    def test_filter_entries_combines_text_and_tag(self):
        v = Vault.create(self.path, "master-password")
        v.add(Entry("GitHub", "dev", "p1", ["work"]))
        v.add(Entry("GitLab", "dev", "p2", ["personal"]))
        v.add(Entry("Netflix", "family", "p3", ["personal"]))
        self.assertEqual(v.all_tags(), ["personal", "work"])
        self.assertEqual(len(v.filter_entries()), 3)
        self.assertEqual([e.name for e in v.filter_entries("git")], ["GitHub", "GitLab"])
        self.assertEqual([e.name for e in v.filter_entries("git", "personal")], ["GitLab"])
        self.assertEqual([e.name for e in v.filter_entries("", "personal")], ["GitLab", "Netflix"])

    def test_generated_password_has_all_character_types(self):
        pw = generate_password(24)
        self.assertEqual(len(pw), 24)
        self.assertTrue(any(c.islower() for c in pw))
        self.assertTrue(any(c.isupper() for c in pw))
        self.assertTrue(any(c.isdigit() for c in pw))
        self.assertTrue(any(not c.isalnum() for c in pw))


if __name__ == "__main__":
    unittest.main()
