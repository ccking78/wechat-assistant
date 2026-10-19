"""Synthetic child process for pipe integration tests. Never imports Wechaty."""
import json
import sys
import time

enabled = False
for line in sys.stdin:
    command = json.loads(line)
    result = {}
    if command["op"] == "start":
        print(json.dumps({"event": "scan", "qr": "synthetic-qr-no-login", "status": 2}), flush=True)
        print(json.dumps({"event": "profile", "account": "synthetic-account", "session": "session-1",
                          "name": "虚构小号", "ready": True}), flush=True)
    elif command["op"] == "bind":
        result = {"room": "synthetic-room", "name": command["name"], "session": "session-1", "account": "synthetic-account"}
    elif command["op"] == "enable":
        enabled = True
    elif command["op"] == "disable":
        enabled = False
    elif command["op"] == "send":
        result = {"submitted": enabled}
    elif command["op"] == "fixture_emit":
        print(json.dumps({"event": "message", "account": "synthetic-account", "session": command.get("session", "session-1"),
            "room": command.get("room", "synthetic-room"), "sender": "synthetic-member", "id": command["message"],
            "timestamp": time.time(), "text": "虚构的普通提问"}), flush=True)
    elif command["op"] == "fixture_logout":
        print(json.dumps({"event": "offline"}), flush=True)
    print(json.dumps({"reply": command["id"], "ok": True, "result": result}), flush=True)
