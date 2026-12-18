import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh, VersionConflict


class TaskCheckpointTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "tasks.sqlite3"
        self.memory = self.session()

    def session(self, namespace="private", agent_id="assistant"):
        return MindMesh.local(self.path, namespace=namespace, agent_id=agent_id)

    def save(self, task_id="episode-12", **fields):
        return self.memory.save_task(task_id, objective="Record episode 12",
                                     source="User-confirmed plan", **fields)

    def test_new_session_lists_unfinished_work_and_loads_exact_checkpoint(self):
        self.save("episode-11", status="done", progress="Published")
        self.save(next_step="Confirm availability", progress="Questions drafted")
        self.save("episode-13", status="blocked", blocker="Waiting for review")
        resumed = self.session()
        first = resumed.list_tasks(limit=1)
        self.assertEqual([task["task_id"] for task in first["tasks"]], ["episode-12"])
        second = resumed.list_tasks(after=first["next"], limit=1)
        self.assertEqual([task["task_id"] for task in second["tasks"]], ["episode-13"])
        self.assertIsNone(second["next"])
        task = resumed.get_task("episode-12")
        self.assertEqual((task["next_step"], task["source"]),
                         ("Confirm availability", "User-confirmed plan"))
        self.assertEqual(resumed.list_tasks(status="done")["tasks"][0]["task_id"], "episode-11")
        self.assertEqual(resumed.recall("episode"), [])

    def test_old_session_cannot_overwrite_a_blocker_or_closed_checkpoint(self):
        first = self.save(next_step="Ask the guest")
        blocked = self.save(status="blocked", blocker="Waiting for confirmation",
                            expected_version=first["version"])
        with self.assertRaises(VersionConflict):
            self.save(next_step="Send an invite", expected_version=first["version"])
        self.assertEqual(self.session().get_task(first["task_id"])["blocker"],
                         "Waiting for confirmation")
        closed = self.save(status="done", progress="Recorded", expected_version=blocked["version"])
        with self.assertRaises(VersionConflict):
            self.save(next_step="Send an invite", expected_version=blocked["version"])
        self.assertEqual(self.session().list_tasks()["tasks"], [])
        self.assertEqual(self.session().get_task(closed["task_id"])["status"], "done")

    def test_checkpoint_scope_covers_both_namespace_and_agent(self):
        self.save(next_step="Ask the guest")
        for other in (self.session(namespace="work"), self.session(agent_id="other")):
            self.assertEqual(other.list_tasks()["tasks"], [])
            with self.assertRaises(LookupError):
                other.get_task("episode-12")

    def test_invalid_states_do_not_create_a_checkpoint(self):
        for data in ({}, {"status": "blocked"}, {"status": "done", "next_step": "Invite"},
                     {"next_step": "Invite", "expected_version": None}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.save(**data)
        self.assertEqual(self.memory.list_tasks()["tasks"], [])
