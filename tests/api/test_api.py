from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_dashboard_seeded():
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    data = response.json()
    assert data["total_nodes"] >= 1
    assert data["simulation_mode"] is True

def test_readings_validation():
    response = client.post("/api/readings", json={
        "serial_number": "DEL-AV-001",
        "pm25": 80, "pm10": 120, "temperature": 25,
        "humidity": 50, "source": "simulation",
    })
    assert response.status_code == 200

def test_unknown_reading_device():
    response = client.post("/api/readings", json={
        "serial_number": "UNKNOWN-001",
        "pm25": 80, "pm10": 120, "temperature": 25,
        "humidity": 50, "source": "simulation",
    })
    assert response.status_code == 404

def test_agent_workflow():
    response = client.post("/api/agents/run")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert "report" in body

def test_auth_login_and_reject_unauthorized_control():
    login = client.post("/api/auth/login", json={
        "email": "admin@smartair.local",
        "password": "admin123",
    })
    assert login.status_code == 200
    unit = client.get("/api/purifiers").json()[0]
    unauthorized = client.post(
        f"/api/purifiers/{unit['id']}/control",
        json={"action": "on", "reason": "Test action"},
    )
    assert unauthorized.status_code == 401

def test_authorized_simulated_control():
    login = client.post("/api/auth/login", json={
        "email": "admin@smartair.local",
        "password": "admin123",
    })
    token = login.json()["access_token"]
    unit = client.get("/api/purifiers").json()[0]
    response = client.post(
        f"/api/purifiers/{unit['id']}/control",
        json={"action": "on", "reason": "Test action"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["feedback_confirmed"] is True
    assert body["actual_device_state"] == "on"

def test_assistant_uses_application_data():
    response = client.post("/api/assistant/query", json={
        "question": "Which location has the highest pollution?",
    })
    assert response.status_code == 200
    assert "PM2.5" in response.json()["answer"]

def test_assistant_offline_node_question():
    response = client.post("/api/assistant/query", json={
        "question": "Which monitoring node requires attention?",
    })
    assert response.status_code == 200
    assert "node" in response.json()["answer"].lower()

def test_simulation_tick_creates_new_readings():
    before = client.get("/api/readings?limit=500").json()
    response = client.post("/api/simulation/tick")
    assert response.status_code == 200
    assert response.json()["mode"] == "simulation"
    assert len(response.json()["created"]) >= 1
    after = client.get("/api/readings?limit=500").json()
    assert len(after) >= len(before)

def test_registration_cannot_assign_privileged_role():
    response = client.post("/api/auth/register", json={
        "email": "new-viewer@example.test",
        "name": "New Viewer",
        "password": "a-strong-password",
        "role": "admin",
    })
    assert response.status_code == 422
