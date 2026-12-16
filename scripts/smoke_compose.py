"""Exercise the deployed HTTP service across a container restart."""
import json
import sys
import time
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8765"
scope = {"namespace": "deployment-smoke", "agent_id": "ci"}


def call(path, payload=None):
    data = None if payload is None else json.dumps({**payload, **scope}).encode()
    req = Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=3) as response:
        return json.load(response)


for attempt in range(20):
    try:
        assert call("/health")["storage"] == "ok"
        break
    except (OSError, AssertionError):
        if attempt == 19:
            raise
        time.sleep(1)

if sys.argv[1] == "write":
    call("/v1/memories", {"key": "briefing.style", "text": "Three bullets",
                          "type": "preference", "expected_version": 0})
elif sys.argv[1] == "read":
    value = call("/v1/context", {"keys": ["briefing.style"]})
    assert value["memories"][0]["text"] == "Three bullets"
else:
    raise SystemExit("Pass write or read")
print("MindMesh deployment check passed:", sys.argv[1])
