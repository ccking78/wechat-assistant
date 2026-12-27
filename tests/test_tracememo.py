"""Connection contracts and credential isolation, using synthetic HTTP responses."""

import httpx
import pytest
from fastapi.testclient import TestClient

from wechat_assistant.app import create_app
from wechat_assistant.tracememo import TraceMemoReader
from test_workflows import FixtureModel, MemoryCredentials

TEST_TOKEN = "a" * 43


def health(ready=False, skill_version="1.3.0"):
    return {"ok": True, "ready": ready, "service": "TraceMemo Reader", "version": "2.5.1",
            "skill": {"name": "tracememo-reader", "version": skill_version, "available": True}}


def test_explicit_check_token_roundtrip_and_no_message_access(tmp_path):
    requests = []

    def handler(request):
        requests.append(request)
        if request.url.path.endswith("/health"):
            return httpx.Response(200, json=health(ready=True))
        assert request.url.path == "/api/v1/skill/tracememo-reader"
        assert request.headers["authorization"] == "Bearer " + TEST_TOKEN
        return httpx.Response(200, json={"version": "1.3.0", "markdown": "untrusted Skill text"})

    credentials, model = MemoryCredentials(), FixtureModel()
    app = create_app(tmp_path, credentials, model,
                     tracememo=TraceMemoReader(httpx.MockTransport(handler)))
    with TestClient(app) as client:
        client.headers["X-App-Token"] = app.state.token
        for _ in range(2):
            assert client.get("/api/state").json()["tracememo"]["status"] == "not_checked"
        assert requests == []
        assert client.post("/api/tracememo/check", json={}).json()["status"] == "token_required"
        saved = client.post("/api/tracememo/token", json={"key": TEST_TOKEN})
        assert saved.json() == {"configured": True}
        assert len(requests) == 1  # Saving credentials never makes an HTTP request.
        result = client.post("/api/tracememo/check", json={}).json()
        assert result["status"] == "connected" and result["authenticated"] is True
        assert result["reading_enabled"] is False
        state = client.get("/api/state")
        assert state.json()["tracememo"]["token_configured"] is True
        assert TEST_TOKEN not in state.text and "untrusted Skill text" not in state.text
        assert all(r.method == "GET" and r.url.host == "127.0.0.1" for r in requests)
        assert "authorization" not in requests[0].headers
        for route in ["/api/tracememo/read", "/api/tracememo/send", "/api/wechat/read"]:
            assert client.post(route, json={}).status_code == 404
        assert client.post("/api/tracememo/check", json={"url": "https://example.com"}).status_code == 422
        assert client.post("/api/tracememo/token", json={"key": "private-invalid-secret"}).status_code == 400
        assert credentials.get("tracememo") == TEST_TOKEN
        assert "private-invalid-secret" not in client.post("/api/tracememo/token", json={"key": "private-invalid-secret"}).text
        assert client.post("/api/tracememo/token", json={"key": ""}).json() == {"configured": False}
        assert client.get("/api/state").json()["tracememo"]["status"] == "not_checked"
        assert model.calls == [] and app.state.store.history() == []
        with app.state.store.db() as db:
            assert db.execute("SELECT COUNT(*) FROM settings").fetchone()[0] == 0


@pytest.mark.parametrize("response,status", [
    (httpx.Response(200, json=health()), "database_not_ready"),
    (httpx.Response(200, json=health(True, "9.0.0")), "version_mismatch"),
    (httpx.Response(200, json={**health(), "ready": "false"}), "check_failed"),
    (httpx.Response(200, json={**health(), "service": "Other service"}), "check_failed"),
    (httpx.Response(200, content=b"x" * 8193), "check_failed"),
    (httpx.Response(200, content=b"not JSON private-response"), "check_failed"),
    (httpx.Response(500, text="private-response"), "check_failed"),
    (httpx.Response(302, headers={"Location": "https://example.com/private"}), "check_failed"),
])
def test_fail_closed_and_never_follow_redirects(response, status):
    requests = []

    def handler(request):
        requests.append(request)
        return response

    result = TraceMemoReader(httpx.MockTransport(handler)).check()
    assert result["status"] == status and result["reading_enabled"] is False
    assert len(requests) == 1 and requests[0].url.host == "127.0.0.1"
    assert "private" not in str(result)


def test_authentication_failure_and_timeout_do_not_leak_secrets():
    def denied(request):
        if request.url.path.endswith("/health"):
            return httpx.Response(200, json=health(True))
        return httpx.Response(401, text="private-response " + TEST_TOKEN)

    result = TraceMemoReader(httpx.MockTransport(denied)).check(TEST_TOKEN)
    assert result["status"] == "token_invalid" and not result["authenticated"]
    assert TEST_TOKEN not in str(result) and "private-response" not in str(result)

    def timeout(request):
        raise httpx.ReadTimeout("private-debug " + TEST_TOKEN, request=request)

    result = TraceMemoReader(httpx.MockTransport(timeout)).check(TEST_TOKEN)
    assert result["status"] == "unavailable" and TEST_TOKEN not in str(result)


def test_credential_backend_failure_preserves_manual_workbench(tmp_path):
    class UnavailableCredentials(MemoryCredentials):
        def get(self, name):
            if name == "tracememo":
                raise RuntimeError("private-vault-details")
            return super().get(name)

    app = create_app(tmp_path, UnavailableCredentials(), FixtureModel())
    with TestClient(app) as client:
        client.headers["X-App-Token"] = app.state.token
        state = client.get("/api/state")
        assert state.status_code == 200
        assert state.json()["tracememo"]["credentials_available"] is False
        result = client.post("/api/tracememo/check", json={})
        assert result.status_code == 503 and "private-vault-details" not in result.text
