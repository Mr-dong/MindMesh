"""Offline scenarios using the public API, a controlled clock and real SQLite."""

import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh, VersionConflict


MEETING = "meeting.earliest"
MIDNIGHT = "2030-04-09T00:00:00+08:00"
TASK = "task.podcast.next"


class PersonalAgentTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "memory.sqlite3"
        self.now = datetime.fromisoformat("2030-04-08T09:00:00+08:00").timestamp()
        self.memory = self.session()

    def session(self, namespace="home", agent_id="assistant"):
        return MindMesh.local(self.path, namespace=namespace, agent_id=agent_id,
                              clock=lambda: self.now)

    def schedule(self):
        self.memory.remember("10:00", key=MEETING, kind="preference", expected_version=0)
        return self.memory.remember("14:00", key=MEETING, kind="preference",
                                    expires_at=MIDNIGHT, expected_version=0)["memory"]

    def test_todays_exception_does_not_change_tomorrows_meeting(self):
        self.schedule()
        other = self.session()
        self.assertEqual(other.context([MEETING])["memories"][0]["text"], "14:00")
        self.assertEqual(other.recall("10"), [])
        # The same midnight expressed in UTC. A preview must not expire today's rule.
        tomorrow = other.context([MEETING], at="2030-04-08T16:00:00Z")
        self.assertEqual(tomorrow["memories"][0]["text"], "10:00")
        self.assertEqual(other.context([MEETING])["memories"][0]["text"], "14:00")
        self.now = datetime.fromisoformat(MIDNIGHT).timestamp()
        self.assertEqual(self.session().context([MEETING])["memories"][0]["text"], "10:00")
        self.assertEqual(other.recall("14"), [])

    def test_invalid_deadline_cannot_replace_a_preference(self):
        self.memory.remember("10:00", key=MEETING)
        for deadline in ("2030-04-09T00:00:00", "2030-04-07T00:00:00Z"):
            with self.subTest(deadline=deadline), self.assertRaises(ValueError):
                self.memory.remember("14:00", key=MEETING, expires_at=deadline)
        self.assertEqual(self.memory.context([MEETING])["memories"][0]["text"], "10:00")

    def test_cancel_exception_and_forget_preference_are_different(self):
        override = self.schedule()
        self.memory.forget(override["id"], expected_version=override["version"])
        self.assertEqual(self.memory.context([MEETING])["memories"][0]["text"], "10:00")
        new = self.memory.remember("16:00", key=MEETING, expires_at=MIDNIGHT,
                                   expected_version=0)["memory"]
        self.memory.forget_key(MEETING, expected_version=new["version"])
        self.now = datetime.fromisoformat(MIDNIGHT).timestamp()
        self.assertEqual(self.session().context([MEETING])["missing_keys"], [MEETING])

    def test_stale_session_cannot_overwrite_or_resurrect_a_rule(self):
        old = self.memory.remember("10:00", key=MEETING)["memory"]
        second = self.session()
        new = second.remember("11:00", key=MEETING, expected_version=old["version"])["memory"]
        with self.assertRaises(VersionConflict):
            self.memory.remember("09:00", key=MEETING, expected_version=old["version"])
        second.forget_key(MEETING, expected_version=new["version"])
        second.remember("12:00", key=MEETING, expected_version=0)
        with self.assertRaises(VersionConflict):
            self.memory.forget_key(MEETING, expected_version=old["version"])
        self.assertEqual(self.session().context([MEETING])["memories"][0]["text"], "12:00")

    def test_resume_latest_task_only_in_the_same_profile(self):
        first = self.memory.remember("写三个采访问题", key=TASK, kind="task")["memory"]
        other = self.session()
        self.assertEqual(other.keys("task.")["keys"], [TASK])
        other.remember("确认录制时间", key=TASK, kind="task", expected_version=first["version"])
        self.assertEqual(self.session().context([TASK])["memories"][0]["text"], "确认录制时间")
        for separate in (self.session(namespace="work"), self.session(agent_id="guest")):
            self.assertEqual(separate.keys()["keys"], [])
            self.assertEqual(separate.recall("录制"), [])
            with self.assertRaises(LookupError):
                separate.get(first["id"])

    def test_context_distinguishes_unknown_from_too_large(self):
        self.memory.remember("简短", key="style")
        self.memory.remember("确认录制时间", key=TASK)
        self.memory.remember("录制")
        result = self.memory.context(["style", TASK, "language"], query="录制", max_chars=4)
        self.assertEqual([m["text"] for m in result["memories"]], ["简短", "录制"])
        self.assertEqual(result["used_chars"], 4)
        self.assertEqual(result["missing_keys"], ["language"])
        self.assertEqual(result["omitted_keys"], [TASK])

    def test_feedback_changes_relevance_and_corrections_reset_it(self):
        first = self.memory.remember("Podcast outline")["memory"]
        self.now += 60
        self.memory.remember("Podcast checklist")
        dinner = self.memory.remember("Dinner recipe")["memory"]
        self.memory.feedback(dinner["id"], "helpful")
        self.assertEqual(self.memory.recall("podcast")[0]["text"], "Podcast checklist")
        self.memory.feedback(first["id"], "helpful")
        self.memory.promote(first["id"])
        ranked = self.session().recall("podcast")
        self.assertEqual([m["text"] for m in ranked], ["Podcast outline", "Podcast checklist"])
        self.memory.feedback(first["id"], "correction", corrected_text="Podcast intro")
        corrected = self.memory.get(first["id"])
        self.assertEqual((corrected["status"], corrected["helpful"]), ("candidate", 0))
        history = [rev["snapshot"]["text"] for rev in corrected["revisions"][-2:]]
        self.assertEqual(history, ["Podcast outline", "Podcast intro"])
        with self.assertRaises(VersionConflict):
            self.memory.feedback(first["id"], "helpful", expected_version=first["version"])
