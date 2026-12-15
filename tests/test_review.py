import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh, VersionConflict


class ReviewTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "memory.sqlite3"
        self.memory = self.session()

    def session(self, namespace="home"):
        return MindMesh.local(self.path, namespace=namespace, agent_id="personal")

    def propose(self, text="Short", **kwargs):
        return self.memory.suggest("briefing.style", text, source="user observation", **kwargs)

    def test_pending_is_not_recalled_until_accepted(self):
        suggestion = self.propose()
        self.assertEqual(self.session().recall("Short"), [])
        self.assertEqual(self.session().suggestions()[0]["id"], suggestion["id"])
        self.session().review(suggestion["id"], "accept")
        self.assertEqual(self.memory.context(["briefing.style"])["memories"][0]["text"], "Short")
        self.assertEqual(self.memory.suggestions(), [])
        with self.assertRaises(VersionConflict):
            self.memory.review(suggestion["id"], "accept")

    def test_dismissed_suggestion_is_not_reopened(self):
        suggestion = self.propose()
        self.memory.review(suggestion["id"], "dismiss")
        duplicate = self.propose()
        self.assertEqual((duplicate["id"], duplicate["status"]), (suggestion["id"], "dismissed"))
        self.assertEqual(self.memory.suggestions(), [])

    def test_stale_approval_is_atomic(self):
        self.memory.remember("Short", key="briefing.style")
        suggestion = self.propose("Long")
        current = self.session().context(["briefing.style"])["memories"][0]
        self.session().remember("Medium", key="briefing.style", expected_version=current["version"])
        with self.assertRaises(VersionConflict):
            self.memory.review(suggestion["id"], "accept")
        self.assertEqual(self.memory.suggestions()[0]["status"], "pending")
        self.assertEqual(self.memory.context(["briefing.style"])["memories"][0]["text"], "Medium")
        self.memory.review(suggestion["id"], "dismiss")

    def test_profiles_cannot_review_each_others_suggestions(self):
        suggestion = self.propose()
        other = self.session("work")
        self.assertEqual(other.suggestions(), [])
        with self.assertRaises(LookupError):
            other.review(suggestion["id"], "accept")

    def test_unkeyed_notes_respect_item_and_character_limits(self):
        for text in ("podcast first", "podcast second", "podcast third"):
            self.memory.remember(text)
        result = self.memory.context(query="podcast", limit=1, max_chars=20)
        self.assertEqual(len(result["memories"]), 1)
        self.assertLessEqual(result["used_chars"], 20)
        self.assertEqual(self.memory.context(query="podcast", max_chars=2)["memories"], [])
