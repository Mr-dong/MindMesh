"""Resume a task from its checkpoint in a new session with an empty chat history."""

from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh, VersionConflict


def demo(path):
    def new_session():
        return MindMesh.local(path, namespace="private", agent_id="assistant")

    first = new_session()
    first.save_task("podcast.ep-11", objective="Publish episode 11", status="done",
                    progress="The episode was published.", source="Publishing log")
    objective = "Prepare the interview for episode 12"
    saved = first.save_task("podcast.ep-12", objective=objective,
                            progress="Outline approved and questions drafted.",
                            next_step="Confirm the recording time with the guest.",
                            source="User confirmed the outline")

    resumed = new_session()
    choices = resumed.list_tasks()["tasks"]
    assert [task["task_id"] for task in choices] == ["podcast.ep-12"]
    checkpoint = resumed.get_task(choices[0]["task_id"])
    print("Resume:", checkpoint["objective"])
    print("Next:", checkpoint["next_step"])

    resumed.save_task(checkpoint["task_id"], objective=objective, status="blocked",
                      progress=checkpoint["progress"], blocker="Waiting for the guest's availability.",
                      source="No availability was provided", expected_version=checkpoint["version"])
    try:
        first.save_task(saved["task_id"], objective=objective, next_step="Send the invite.",
                        source="Stale session", expected_version=saved["version"])
    except VersionConflict:
        print("Old session write rejected. Current blocker:",
              new_session().get_task(saved["task_id"])["blocker"])
    else:
        raise AssertionError("the old version must not overwrite the blocker")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        demo(Path(directory) / "tasks.sqlite3")
