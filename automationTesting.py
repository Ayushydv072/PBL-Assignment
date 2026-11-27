"""Automated end-to-end API route tests using the requests library."""

import os
import sys
import time
import requests


BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def wait_for_server(timeout_seconds: int = 20) -> None:
    """Wait until the API /health endpoint responds with HTTP 200."""
    deadline = time.time() + timeout_seconds
    last_error = None
    while time.time() < deadline:
        try:
            response = requests.get(f"{BASE_URL}/health", timeout=2)
            if response.status_code == 200:
                return
        except requests.RequestException as exc:
            last_error = exc
        time.sleep(0.5)
    raise RuntimeError(f"API server at {BASE_URL} did not become healthy: {last_error}")


def test_root_endpoint() -> None:
    """Verify GET / returns service metadata."""
    wait_for_server()
    response = requests.get(f"{BASE_URL}/", timeout=5)
    assert response.status_code == 200, f"Expected 200, got {response.status_code}"
    body = response.json()
    assert body["framework"] == "FastAPI"
    assert body["status"] == "running"


def test_health_endpoint() -> None:
    """Verify GET /health reports healthy database connectivity."""
    wait_for_server()
    response = requests.get(f"{BASE_URL}/health", timeout=5)
    assert response.status_code == 200, f"Expected 200, got {response.status_code}"
    body = response.json()
    assert body["status"] == "healthy"
    assert body["database"] in {"postgresql", "sqlite"}


def test_notes_crud_lifecycle() -> None:
    """Exercise POST, GET (list/filter/single), PUT, PATCH toggle, and DELETE routes."""
    wait_for_server()

    # 1. Create note
    create_payload = {
        "title": "Containerize FastAPI PBL",
        "content": "Add Dockerfile, docker-compose.yml, and CI/CD pipeline",
        "category": "DevOps",
        "completed": False,
    }
    create_resp = requests.post(f"{BASE_URL}/notes", json=create_payload, timeout=5)
    assert create_resp.status_code == 201, f"Expected 201, got {create_resp.status_code}"
    created = create_resp.json()
    note_id = created["id"]
    assert created["title"] == create_payload["title"]
    assert created["category"] == "DevOps"
    assert created["completed"] is False

    # 2. List and filter notes
    list_resp = requests.get(f"{BASE_URL}/notes", params={"category": "DevOps"}, timeout=5)
    assert list_resp.status_code == 200
    notes = list_resp.json()
    assert any(item["id"] == note_id for item in notes)

    # 3. Get single note
    get_resp = requests.get(f"{BASE_URL}/notes/{note_id}", timeout=5)
    assert get_resp.status_code == 200
    assert get_resp.json()["title"] == create_payload["title"]

    # 4. Update note
    update_payload = {
        "title": "Containerize FastAPI PBL (Updated)",
        "content": "Verified with PostgreSQL and GitHub Actions",
    }
    put_resp = requests.put(f"{BASE_URL}/notes/{note_id}", json=update_payload, timeout=5)
    assert put_resp.status_code == 200
    assert put_resp.json()["title"] == update_payload["title"]

    # 5. Toggle completion
    toggle_resp = requests.patch(f"{BASE_URL}/notes/{note_id}/toggle", timeout=5)
    assert toggle_resp.status_code == 200
    assert toggle_resp.json()["completed"] is True

    # 6. Filter completed notes
    completed_resp = requests.get(f"{BASE_URL}/notes", params={"completed": "true"}, timeout=5)
    assert completed_resp.status_code == 200
    assert any(item["id"] == note_id for item in completed_resp.json())

    # 7. Delete note and confirm 404 afterwards
    delete_resp = requests.delete(f"{BASE_URL}/notes/{note_id}", timeout=5)
    assert delete_resp.status_code == 200
    assert delete_resp.json() == {"deleted": True, "id": note_id}

    missing_resp = requests.get(f"{BASE_URL}/notes/{note_id}", timeout=5)
    assert missing_resp.status_code == 404


def test_validation_and_not_found() -> None:
    """Verify validation errors (422) and missing routes/resources (404)."""
    wait_for_server()

    invalid_resp = requests.post(f"{BASE_URL}/notes", json={"title": ""}, timeout=5)
    assert invalid_resp.status_code == 422

    missing_note = requests.get(f"{BASE_URL}/notes/999999", timeout=5)
    assert missing_note.status_code == 404

    unknown_route = requests.get(f"{BASE_URL}/unknown-route", timeout=5)
    assert unknown_route.status_code == 404


def run_all() -> None:
    """Run all automated API tests when executed as a standalone script."""
    tests = [
        test_root_endpoint,
        test_health_endpoint,
        test_notes_crud_lifecycle,
        test_validation_and_not_found,
    ]
    for fn in tests:
        fn()
        print(f"PASSED: {fn.__name__}")
    print("All automated API route tests passed!")


if __name__ == "__main__":
    try:
        run_all()
    except Exception as exc:
        print(f"TEST FAILURE: {exc}", file=sys.stderr)
        sys.exit(1)
