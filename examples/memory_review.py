"""Review an inferred preference before it becomes active. Uses temporary storage."""

from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh, VersionConflict


def demo(path):
    def session():
        return MindMesh.local(path, namespace="demo", agent_id="personal")

    assistant = session()
    # The host may notice a pattern. The source should describe the evidence.
    suggestion = assistant.suggest(
        "briefing.style", "Three bullets and one next step",
        source="User requested shorter briefings in two sessions",
    )
    print("Before review:", assistant.context(["briefing.style"])["missing_keys"])
    reviewer = session()
    print("Pending:", reviewer.suggestions()[0]["text"])
    # Simulate a user explicitly accepting the displayed suggestion.
    reviewer.review(suggestion["id"], "accept")
    print("After approval:", session().context(["briefing.style"])["memories"][0]["text"])

    proposal = assistant.suggest("briefing.style", "One bullet only",
                                 source="Possible preference from one session")
    current = session().context(["briefing.style"])["memories"][0]
    session().remember("Five bullets", key="briefing.style", source="user",
                       expected_version=current["version"])
    try:
        reviewer.review(proposal["id"], "accept")
    except VersionConflict:
        print("Stale suggestion blocked. Ask the user to review the new preference.")
    reviewer.review(proposal["id"], "dismiss")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        demo(Path(directory) / "demo.sqlite3")
