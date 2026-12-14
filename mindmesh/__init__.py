"""MindMesh: portable persistent memory for AI agents."""
from urllib.request import Request, urlopen
import json


class MindMesh:
    def __init__(self, base_url="http://127.0.0.1:8765", namespace="default", agent_id="agent", timeout=10):
        self.base_url = base_url.rstrip("/")
        self.namespace = namespace
        self.agent_id = agent_id
        self.timeout = timeout

    def _post(self, path, payload):
        body = json.dumps(payload).encode()
        req = Request(self.base_url + path, data=body, headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(req, timeout=self.timeout) as response:
            return json.loads(response.read().decode())

    def remember(self, text, kind="fact", source="agent", confidence=0.6, tags=None):
        return self._post("/v1/memories", {"namespace": self.namespace, "agent_id": self.agent_id, "text": text,
            "type": kind, "source": source, "confidence": confidence, "tags": tags or []})

    def recall(self, query, limit=5):
        return self._post("/v1/recall", {"namespace": self.namespace, "agent_id": self.agent_id, "query": query, "limit": limit})["memories"]

    def feedback(self, memory_id, outcome, note="", corrected_text=None):
        payload={"memory_id": memory_id, "namespace": self.namespace, "agent_id": self.agent_id, "outcome": outcome, "note": note}
        if corrected_text is not None: payload["corrected_text"]=corrected_text
        return self._post("/v1/feedback", payload)
