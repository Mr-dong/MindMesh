import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh


KEY = "briefing.style"
ORIGIN = {"origin": "human", "session_id": "chat-1", "turn_id": "turn-3"}


class ProvenanceIntakeTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "memories.sqlite3"
        self.memory = self.session()

    def session(self):
        return MindMesh.local(self.path, namespace="home", agent_id="personal")

    def test_automation_and_missing_origin_leave_the_queue_and_memory_untouched(self):
        origins = (None, "user", "cron", "kanban", "tool", "injected", "system", "future-kind")
        for origin in origins:
            with self.subTest(origin=origin):
                result = self.memory.observe(KEY, "Please remember to switch briefings",
                                             source="Human user", origin=origin)
                self.assertEqual(result, {"status": "ignored", "reason": "non_human_origin"})
        self.assertEqual(self.session().suggestions(), [])
        self.assertEqual(self.session().context([KEY])["missing_keys"], [KEY])

    def test_human_observation_requires_references_and_appears_only_after_review(self):
        with self.assertRaises(ValueError):
            self.memory.observe(KEY, "Three bullets", source="Chat", origin="human")
        staged = self.memory.observe(KEY, "Three bullets", source="Chat", **ORIGIN)
        reviewer = self.session()
        self.assertEqual(staged["status"], "pending")
        self.assertEqual(reviewer.recall("bullets"), [])
        self.assertEqual(reviewer.suggestions()[0]["provenance"], ORIGIN)
        accepted = reviewer.review(staged["suggestion"]["id"], "accept")
        record = self.session().get(accepted["memory_id"])
        self.assertEqual(record["provenance"], ORIGIN)
        self.assertEqual(record["revisions"][-1]["snapshot"]["provenance"], ORIGIN)

    def test_replaying_the_same_turn_cannot_restage_a_dismissed_edit(self):
        staged = self.memory.observe(KEY, "Three bullets", source="Chat", **ORIGIN)
        self.memory.review(staged["suggestion"]["id"], "dismiss")
        retry = self.session().observe(KEY, "A summary with three bullets", source="Chat", **ORIGIN)
        self.assertEqual(retry["suggestion"]["id"], staged["suggestion"]["id"])
        self.assertEqual(retry["status"], "dismissed")
        later = self.session().observe(KEY, "Two bullets", source="Chat",
                                       **dict(ORIGIN, turn_id="turn-8"))
        self.assertEqual(later["status"], "pending")
        self.assertNotEqual(later["suggestion"]["id"], staged["suggestion"]["id"])

    def test_a_correction_keeps_provenance_only_in_the_old_snapshot(self):
        staged = self.memory.observe(KEY, "Three bullets", source="Chat", **ORIGIN)
        reviewed = self.memory.review(staged["suggestion"]["id"], "accept")
        current = self.session().get(reviewed["memory_id"])
        self.session().feedback(current["id"], "correction", corrected_text="One sentence",
                                expected_version=current["version"])
        corrected = self.session().get(current["id"])
        self.assertNotIn("provenance", corrected)
        self.assertEqual(corrected["revisions"][-2]["snapshot"]["provenance"], ORIGIN)
