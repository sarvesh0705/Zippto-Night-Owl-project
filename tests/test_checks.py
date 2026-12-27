import pytest
from fastapi.testclient import TestClient

from backend.data_service import get_service
from backend.main import app


def test_delivered_orders():
    assert get_service().checks["delivered_orders"] == 316981


def test_night_share():
    assert abs(get_service().checks["night_share_pct"] - 16.89) < 0.02


def test_margin_by_period():
    checks = get_service().checks
    assert abs(checks["night_margin_per_order"] - (-21.52)) < 0.02
    assert abs(checks["day_margin_per_order"] - 97.17) < 0.02


def test_duplicate_and_raw_utc_counts():
    checks = get_service().checks
    assert checks["duplicates_removed"] == 3702
    assert checks["raw_utc_rows"] == 102224


def test_experiment_night_orders_per_user():
    metrics = get_service().experiment()["metrics"]
    metric = next(row for row in metrics if row["metric"] == "Night orders per user")
    assert abs(metric["free"] - 0.7467) < 0.0002
    assert abs(metric["control"] - 0.6501) < 0.0002


@pytest.fixture
def client():
    return TestClient(app)


def test_api_endpoints(client):
    for path in ["health", "kpis", "trends", "drilldown", "economics", "experiment", "answers", "options"]:
        response = client.get(f"/{path}")
        assert response.status_code == 200, (path, response.text)


def test_web_app_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_report_status_endpoint(client):
    response = client.get("/report/status")
    assert response.status_code == 200
    assert "smtp_configured" in response.json()


def test_report_pdf_endpoint(client):
    response = client.get("/report/pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


def test_rag_status_endpoint(client):
    response = client.get("/rag/status")
    assert response.status_code == 200
    assert "configured" in response.json()
    assert "documents" in response.json()


def test_rag_requires_openai_key(client):
    import os

    if os.getenv("OPENAI_API_KEY"):
        return
    response = client.post("/rag/query", json={"question": "What is the night margin?"})
    assert response.status_code == 503


def test_answer_table_contains_all_12_questions(client):
    response = client.get("/answers")
    assert response.status_code == 200
    answers = response.json()["answers"]
    assert len(answers) == 12
    assert all(answer["sql"].strip() for answer in answers)


def test_raw_duplicate_count_matches_check():
    assert get_service().checks["duplicates_removed"] == 3702


def test_agent_status_endpoint(client):
    response = client.get("/agent/status")
    assert response.status_code == 200
    assert response.json()["action_confirmation"] is True


def test_agent_requires_openai_key(client):
    import os

    if os.getenv("OPENAI_API_KEY"):
        return
    response = client.post("/agent/query", json={"question": "Which city loses the most?"})
    assert response.status_code == 200


def test_agent_cancel_expired_action(client):
    response = client.post("/agent/cancel", json={"action_id": "missing"})
    assert response.status_code == 409


def test_offline_agent_answers_configured_question(client):
    import os

    if os.getenv("OPENAI_API_KEY"):
        return
    response = client.post("/agent/query", json={"question": "Run question 6"})
    assert response.status_code == 200
    body = response.json()
    assert "contribution margin" in body["answer"].lower()
    assert body["chart"] is not None
