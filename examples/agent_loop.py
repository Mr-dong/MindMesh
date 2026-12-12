"""Framework-neutral adapter sketch; replace the placeholder model call."""
from mindmesh import MindMesh

memory = MindMesh(namespace="demo", agent_id="example-agent")
request = "Help me find the export option again"
recalled = memory.recall(request, limit=4)
context = "\n".join(f"[{m['type']} · {m['confidence']:.0%}] {m['text']}" for m in recalled)
print("Add this bounded block to your agent prompt:\n", context)

# After your agent completes a task, remember only stable and useful knowledge:
# saved = memory.remember("Exports are under Settings → Data", kind="procedure", source="verified-task")
# memory.feedback(saved["id"], "helpful", "User successfully exported the report")
