import os
os.environ["DATABASE_URL"] = "sqlite:///./test_socialpilot.db"
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_register_and_approval_gate():
    import uuid
    email = f"test-{uuid.uuid4().hex[:8]}@example.com"
    token = client.post("/api/auth/register", json={"email": email, "password": "strong-pass-123"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    generated = client.post("/api/posts/generate", headers=headers, json={"business_name":"Demo Cafe", "topic":"New coffee menu", "platform":"Instagram"})
    assert generated.status_code == 200
    post_id = generated.json()["post"]["id"]
    blocked = client.post(f"/api/posts/{post_id}/publish", headers=headers)
    assert blocked.status_code == 403
    approved = client.post(f"/api/posts/{post_id}/approve", headers=headers)
    assert approved.status_code == 200 and approved.json()["approved"] is True
