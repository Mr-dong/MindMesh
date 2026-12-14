"""HTTP example. Run python -m mindmesh serve in another terminal first."""

from uuid import uuid4

from mindmesh import MindMesh


def demo():
    # Use a fresh, synthetic profile each time. No email is read or sent.
    profile = f"example-{uuid4().hex}"
    assistant = MindMesh(namespace=profile, agent_id="personal")
    preference = assistant.remember("Three bullets and one next action.",
                                    key="briefing.style", kind="preference",
                                    source="user", expected_version=0)["memory"]
    assistant.remember("Podcast recording needs a sound check.", kind="lesson")
    assistant.remember("Dinner guests arrive at seven.", kind="fact")

    another_session = MindMesh(namespace=profile, agent_id="personal")
    result = another_session.context(["briefing.style", "briefing.language"],
                                     query="podcast recording", max_chars=120)
    for item in result["memories"]:
        print(item["key"] or "note", item["text"])
    print("Ask the user about", result["missing_keys"])
    print("Skipped for space", result["omitted_keys"])

    updated = another_session.feedback(
        preference["id"], "correction", corrected_text="One paragraph and one next action.",
        expected_version=preference["version"], note="User changed the briefing format",
    )["memory"]
    print("Current preference", updated["text"])
    print("Revision actions", [r["action"] for r in assistant.get(updated["id"])["revisions"]])


if __name__ == "__main__":
    demo()
