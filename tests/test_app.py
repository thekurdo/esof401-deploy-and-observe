from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "task-api"


def test_create_and_read_task():
    created = client.post("/tasks", json={"title": "write the report"})
    assert created.status_code == 201
    task_id = created.json()["id"]

    fetched = client.get(f"/tasks/{task_id}")
    assert fetched.status_code == 200
    assert fetched.json()["title"] == "write the report"


def test_missing_task_returns_404():
    assert client.get("/tasks/999999").status_code == 404


def test_empty_title_is_rejected():
    assert client.post("/tasks", json={"title": ""}).status_code == 422


def test_delete_task():
    task_id = client.post("/tasks", json={"title": "temporary"}).json()["id"]
    assert client.delete(f"/tasks/{task_id}").status_code == 204
    assert client.get(f"/tasks/{task_id}").status_code == 404


def test_simulated_error_returns_500():
    assert client.get("/simulate/error").status_code == 500


def test_metrics_are_exposed():
    client.get("/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text
    assert 'path="/health"' in response.text
