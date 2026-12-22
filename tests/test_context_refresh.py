import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh


class ContextRefreshTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "memory.sqlite3"
        self.now = 1893456000.0  # 2030-01-01 UTC
        self.reader = self.session()
        self.writer = self.session()

    def session(self, namespace="personal"):
        return MindMesh.local(self.path, namespace=namespace, clock=lambda: self.now)

    def save(self, text, key="meeting.time", version=0, **kwargs):
        return self.writer.remember(text, key=key, expected_version=version, **kwargs)["memory"]

    def refresh(self, token=None, **kwargs):
        return self.reader.context_if_changed(["meeting.time"], token=token, **kwargs)

    def test_other_session_update_and_forget_invalidate_cached_context(self):
        first = self.save("After 10")
        initial = self.refresh()
        self.assertTrue(initial["changed"])
        self.assertFalse(self.refresh(initial["token"])["changed"])
        second = self.save("After 11", version=first["version"])
        updated = self.refresh(initial["token"])
        self.assertEqual(updated["context"]["memories"][0]["text"], "After 11")
        self.writer.forget_key("meeting.time", expected_version=second["version"])
        removed = self.refresh(updated["token"])
        self.assertEqual(removed["context"]["missing_keys"], ["meeting.time"])

    def test_expiry_restores_default_without_a_write(self):
        self.save("After 10")
        self.save("After 14 today", expires_at="2030-01-01T01:00:00+00:00")
        initial = self.refresh()
        self.assertEqual(initial["context"]["memories"][0]["text"], "After 14 today")
        self.now += 3601
        refreshed = self.refresh(initial["token"])
        self.assertTrue(refreshed["changed"])
        self.assertEqual(refreshed["context"]["memories"][0]["text"], "After 10")

    def test_unrelated_writes_and_usage_do_not_invalidate_or_increment_usage(self):
        item = self.save("After 10")
        initial = self.refresh()
        self.assertEqual(self.writer.get(item["id"])["uses"], 0)
        self.save("English", key="language")
        self.writer.context(["meeting.time"])
        same = self.refresh(initial["token"])
        self.assertFalse(same["changed"])
        self.assertIsNone(same["context"])
        self.assertEqual(self.writer.get(item["id"])["uses"], 1)

    def test_scope_budget_and_missing_keys_are_part_of_snapshot(self):
        self.save("After 10")
        initial = self.refresh()
        self.assertTrue(self.refresh(initial["token"], max_chars=2)["changed"])
        other = self.session("work").context_if_changed(["meeting.time"], token=initial["token"])
        self.assertEqual(other["context"]["missing_keys"], ["meeting.time"])
        missing = self.reader.context_if_changed(["new.key"])
        self.save("New fact", key="new.key")
        self.assertTrue(self.reader.context_if_changed(["new.key"], token=missing["token"])["changed"])

    def test_invalid_inputs(self):
        for keys, kwargs in (([], {}), (["bad "], {}), (["x"], {"token": "bad"}),
                             (["x"], {"limit": True}), (["x"], {"max_chars": 0})):
            with self.subTest(keys=keys, kwargs=kwargs), self.assertRaises(ValueError):
                self.reader.context_if_changed(keys, **kwargs)
