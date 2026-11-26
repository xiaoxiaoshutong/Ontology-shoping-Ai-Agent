"""API 冒烟测试。"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_chat_endpoint():
    resp = client.post(
        "/api/chat", json={"message": "订单 A1024 什么状态？", "session_id": "s-api-1"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["session_id"] == "s-api-1"
    assert "SIGNED" in data["answer"]
    assert data["intent"] == "query_order"
