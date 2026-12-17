import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh


class MemorySearchTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "memory.sqlite3"
        self.now = datetime.fromisoformat("2030-04-08T09:00:00+08:00").timestamp()
        self.memory = self.session()

    def session(self, profile="home"):
        return MindMesh.local(self.path, namespace=profile, agent_id="personal", clock=lambda: self.now)

    def test_find_task_by_label_and_key_in_a_fresh_session(self):
        saved = self.memory.remember("确认嘉宾录音时间", kind="task", key="task.podcast.next",
                                     tags=["播客", "Personal"])["memory"]
        self.memory.remember("播客录音检查清单", kind="procedure", tags=["播客", "Personal"])
        self.memory.remember("重做封面", kind="task", key="task.podcast.cover", tags=["播客"])
        second = self.session()
        for query in ("上次播客做到哪了", "ＰＯＤＣＡＳＴ"):
            with self.subTest(query=query):
                results = second.recall(query, kinds=["task"], tags=["播客", "personal"])
                self.assertEqual([item["id"] for item in results], [saved["id"]])

    def test_chinese_phrase_beats_scattered_characters(self):
        self.memory.remember("酒水留给店主，另订会议室")
        expected = self.memory.remember("酒店预订确认")["memory"]
        matches = self.session().recall("酒店")
        self.assertEqual(matches[0]["id"], expected["id"])

    def test_search_does_not_expose_other_profiles_or_inactive_memories(self):
        self.session("work").remember("Flights work")
        saved = self.memory.remember("Flights old draft")["memory"]
        self.memory.forget(saved["id"])
        self.memory.remember("Flights proposed", key="trip.first")
        self.memory.remember("Trains only", key="trip.first",
                             expires_at="2030-04-09T00:00:00+08:00")
        self.memory.suggest("trip.second", "Flights pending", source="user observation")
        self.assertEqual(self.session().recall("Flights"), [])
        self.now = datetime.fromisoformat("2030-04-09T00:00:00+08:00").timestamp()
        self.assertEqual([item["text"] for item in self.session().recall("Flights")],
                         ["Flights proposed"])

    def test_invalid_filters_are_rejected(self):
        for filters in ({"tags": "home"}, {"kinds": [42]}, {"tags": ["a"] * 21}):
            with self.subTest(filters=filters), self.assertRaises(ValueError):
                self.memory.recall("podcast", **filters)
