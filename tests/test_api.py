from fastapi.testclient import TestClient

from autotc.api import create_app


def test_api_import_and_edit(settings):
    client = TestClient(create_app(settings))
    response = client.post("/api/teachers/import", json={"teachers": [{"name": "Ada Example", "email": "ada@example.edu", "research_summary": "ML", "homepage": "https://example.edu/ada"}]})
    assert response.status_code == 200
    teacher_id = response.json()["teachers"][0]["id"]
    response = client.patch(f"/api/teachers/{teacher_id}", json={"email": "ada2@example.edu"})
    assert response.status_code == 200
    assert response.json()["teachers"][0]["email"] == "ada2@example.edu"


def test_live_actions_have_confirmation_gate(settings):
    client = TestClient(create_app(settings))
    assert client.post("/api/score", json={"mode": "live"}).status_code == 409
    assert client.post("/api/drafts/generate", json={"mode": "live"}).status_code == 409


def test_profile_upload_extracts_text_without_network(settings):
    client = TestClient(create_app(settings))
    response = client.post(
        "/api/materials/profile",
        files={"file": ("profile.txt", b"Reliable ML and data-centric AI.", "text/plain")},
    )
    assert response.status_code == 200
    assert response.json()["candidate_profile"] == "Reliable ML and data-centric AI."
    assert response.json()["materials"][0]["kind"] == "profile"
