"""Pick a meeting slot, resume a task and apply feedback across fresh sessions.

Run from the repository root with python -m examples.personal_agent.
The calendar slots and clock are synthetic. SQLite is real and temporary.
"""

from datetime import datetime, time
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh, VersionConflict

EARLIEST = "meeting.earliest"
NEXT_STEP = "task.podcast.next"


def suggest(memory, free_slots):
    """Pass future, available start times in the user's local timezone."""
    for slot in sorted(free_slots):
        if slot.utcoffset() is None:
            raise ValueError("use timezone-aware calendar slots")
        result = memory.context([EARLIEST], at=slot.isoformat())
        if result["missing_keys"] or result["omitted_keys"]:
            return "Ask for the earliest acceptable time"
        rule = result["memories"][0]
        if slot.time() >= time.fromisoformat(rule["text"]):
            return slot.strftime("%H:%M")
    return "Ask for another day"


def demo(db):
    now = datetime.fromisoformat("2030-04-08T08:00:00+08:00")

    def session(profile="private"):
        return MindMesh.local(db, namespace=profile, agent_id="assistant",
                              clock=lambda: now.timestamp())

    def slots(day):
        return [datetime.fromisoformat(f"2030-04-{day}T{hour}:00:00+08:00")
                for hour in ("09", "10", "11", "14", "16")]

    first = session()
    first.remember("10:00", key=EARLIEST, kind="preference", source="user")
    first.remember("Outline approved. Next, draft three interview questions.",
                   key=NEXT_STEP, kind="task", source="user")
    print("Usual first slot      ", suggest(first, slots("08")))

    # The user said "today only". Use midnight in the user's timezone.
    second = session()
    second.remember("14:00", key=EARLIEST, kind="preference", source="user",
                    expires_at="2030-04-09T00:00:00+08:00", expected_version=0)
    print("Today only            ", suggest(second, slots("08")))
    print("Planning tomorrow now ", suggest(second, slots("09")))
    print("Work profile          ", suggest(session("work"), slots("08")))

    now = datetime.fromisoformat("2030-04-09T08:00:00+08:00")
    third = session()
    print("After midnight        ", suggest(third, slots("09")))
    prior = third.context([EARLIEST])["memories"][0]
    third.remember("11:00", key=EARLIEST, kind="preference", source="user",
                   expected_version=prior["version"])
    print("New standing rule     ", suggest(session(), slots("09")))
    try:
        first.remember("09:00", key=EARLIEST, expected_version=prior["version"])
    except VersionConflict:
        print("Older session         ", "Update blocked. Re-read the preference.")

    task = third.context([NEXT_STEP])["memories"][0]
    print("Resume podcast        ", task["text"])
    third.remember("Questions drafted. Next, confirm the recording time.",
                   key=NEXT_STEP, kind="task", source="task-result",
                   expected_version=task["version"])
    print("Next session          ", session().context([NEXT_STEP])["memories"][0]["text"])

    # Two equally relevant notes. The user's outcome changes their ranking.
    third.remember("Podcast interview outline", kind="lesson")
    now = now.replace(minute=1)
    third.remember("Podcast interview checklist", kind="lesson")
    third.remember("Dinner recipe", kind="fact")
    notes = third.context(query="podcast interview", max_chars=80)["memories"]
    print("Before feedback       ", [note["text"] for note in notes])
    helpful = next(note for note in notes if note["text"] == "Podcast interview outline")
    third.feedback(helpful["id"], "helpful", "Used during recording",
                   expected_version=helpful["version"])
    print("After feedback        ", [item["text"] for item in
                                     session().context(query="podcast interview")["memories"]])


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        demo(Path(folder) / "assistant.sqlite3")
