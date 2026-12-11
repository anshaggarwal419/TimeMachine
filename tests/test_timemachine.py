
import json
import pytest
import httpx

from fastapi.testclient import TestClient

from backend.main import app
from backend import database
from backend.fault_engine import clear_faults
from backend.response_diff import diff_bodies

from demo_app.main import app as demo_app


# ========================================
# TEST ENVIRONMENT SETUP
# ========================================

@pytest.fixture
def api(tmp_path, monkeypatch):

    # Use a separate temporary database
    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "test_timemachine.db"
    )

    # Save the original HTTP client
    original_client = httpx.AsyncClient

    # Connect directly to the demo application
    def local_client(*args, **kwargs):

        kwargs["transport"] = httpx.ASGITransport(
            app=demo_app
        )

        return original_client(*args, **kwargs)

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        local_client
    )

    clear_faults()

    try:

        with TestClient(app) as client:
            yield client

    finally:

        clear_faults()


# ========================================
# TEST 1: EMPTY DATABASE
# ========================================

def test_empty_history(api):

    response = api.get("/history")

    assert response.status_code == 200

    assert response.json() == []

    assert api.get("/replays").json() == []


# ========================================
# TEST 2: PRODUCT REQUEST RECORDING
# ========================================

def test_record_products(api):

    response = api.get("/proxy/products")

    assert response.status_code == 200

    products = response.json()

    assert len(products) == 3

    history = api.get("/history").json()

    assert len(history) == 1

    assert history[0]["method"] == "GET"

    assert history[0]["path"] == "/products"

    assert history[0]["status_code"] == 200

    assert history[0]["latency"] >= 0


# ========================================
# TEST 3: POST ORDER REQUEST
# ========================================

def test_record_order(api):

    payload = {
        "product_id": 1,
        "quantity": 2
    }

    response = api.post(
        "/proxy/orders",
        json=payload
    )

    assert response.status_code == 201

    assert response.json()["order_id"] == 101

    history = api.get("/history").json()

    record = history[0]

    assert record["method"] == "POST"

    assert record["path"] == "/orders"

    assert json.loads(
        record["request_body"]
    ) == payload


# ========================================
# TEST 4: INVALID API ENDPOINT
# ========================================

def test_invalid_endpoint(api):

    response = api.get("/proxy/invalid")

    assert response.status_code == 404

    history = api.get("/history").json()

    assert history[0]["status_code"] == 404

    assert history[0]["path"] == "/invalid"


# ========================================
# TEST 5: FAULT INJECTION
# ========================================

def test_fault_injection(api):

    response = api.put(
        "/faults",
        json={
            "path": "/products",
            "mode": "error_500"
        }
    )

    assert response.status_code == 200

    failed_request = api.get("/proxy/products")

    assert failed_request.status_code == 500

    assert failed_request.headers[
        "X-TimeMachine-Fault"
    ] == "error_500"

    history = api.get("/history").json()

    assert history[0]["status_code"] == 500


# ========================================
# TEST 6: CLEAR FAULT RULES
# ========================================

def test_clear_faults(api):

    api.put(
        "/faults",
        json={
            "path": "/products",
            "mode": "error_503"
        }
    )

    assert api.get(
        "/proxy/products"
    ).status_code == 503

    response = api.delete("/faults")

    assert response.status_code == 200

    assert api.get("/faults").json() == []

    assert api.get(
        "/proxy/products"
    ).status_code == 200


# ========================================
# TEST 7: SIMULATED TIMEOUT
# ========================================

def test_timeout(api):

    api.put(
        "/faults",
        json={
            "path": "/products",
            "mode": "timeout",
            "delay_ms": 100
        }
    )

    response = api.get("/proxy/products")

    assert response.status_code == 504

    assert response.json()["detail"] == \
        "Simulated gateway timeout"

    history = api.get("/history").json()

    assert history[0]["latency"] >= 100


# ========================================
# TEST 8: REQUEST REPLAY AND STORAGE
# ========================================

def test_replay_and_storage(api):

    api.put(
        "/faults",
        json={
            "path": "/products",
            "mode": "error_500"
        }
    )

    api.get("/proxy/products")

    history = api.get("/history").json()

    request_id = history[0]["id"]

    api.delete("/faults")

    response = api.post(
        f"/replay/{request_id}"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["original"]["status_code"] == 500

    assert result["replayed"]["status_code"] == 200

    assert result["comparison"]["status_changed"]

    assert result["comparison"]["body_changed"]

    assert not result["comparison"][
        "responses_identical"
    ]

    replay_history = api.get("/replays").json()

    assert len(replay_history) == 1

    assert replay_history[0]["replay_id"] == \
        result["replay_id"]

    assert replay_history[0]["original"]["id"] == \
        request_id


# ========================================
# TEST 9: JSON DIFFERENCE ENGINE
# ========================================

def test_json_differences():

    before = json.dumps({
        "product": {
            "price": 50000,
            "stock": 10
        },
        "debug": True
    })

    after = json.dumps({
        "product": {
            "price": 45000,
            "stock": 10
        },
        "discount": 10
    })

    result = diff_bodies(before, after)

    changes = {
        item["path"]: item
        for item in result["changes"]
    }

    assert len(changes) == 3

    assert changes["/product/price"]["type"] == \
        "modified"

    assert changes["/product/price"]["before"] == 50000

    assert changes["/product/price"]["after"] == 45000

    assert changes["/debug"]["type"] == "removed"

    assert changes["/discount"]["type"] == "added"

    assert result["truncated"] is False

    # Different key order should not count as a change

    same = diff_bodies(
        '{"a":1,"b":2}',
        '{"b":2,"a":1}'
    )

    assert same["changes"] == []


# ========================================
# TEST 10: COMPLETE SESSION REPLAY
# ========================================

def test_session_replay(api):

    api.get("/proxy/products")

    api.post(
        "/proxy/orders",
        json={
            "product_id": 1,
            "quantity": 2
        }
    )

    api.post(
        "/proxy/payment",
        json={
            "order_id": 101,
            "amount": 50000
        }
    )

    history = api.get("/history").json()

    ids = [
        record["id"]
        for record in reversed(history)
    ]

    response = api.post(
        "/sessions/replay",
        json={
            "request_ids": ids,
            "stop_on_error": False
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total_requested"] == 3

    assert result["total_executed"] == 3

    assert result["successful"] == 3

    assert result["failed"] == 0

    assert result["skipped"] == 0

    assert [
        r["request_id"]
        for r in result["results"]
    ] == ids


# ========================================
# TEST 11: STOP ON FIRST FAILURE
# ========================================

def test_stop_on_error(api):

    api.get("/proxy/products")

    api.get("/proxy/invalid")

    api.get("/proxy/products")

    history = api.get("/history").json()

    ids = [
        record["id"]
        for record in reversed(history)
    ]

    response = api.post(
        "/sessions/replay",
        json={
            "request_ids": ids,
            "stop_on_error": True
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total_requested"] == 3

    assert result["total_executed"] == 2

    assert result["successful"] == 1

    assert result["failed"] == 1

    assert result["skipped"] == 1


# ========================================
# TEST 12: NONEXISTENT REQUEST ID
# ========================================

def test_missing_request(api):

    response = api.post("/replay/999999")

    assert response.status_code == 404

    assert response.json()["detail"] == \
        "Request not found"

    response = api.post(
        "/sessions/replay",
        json={
            "request_ids": [999999],
            "stop_on_error": False
        }
    )

    assert response.status_code == 404


# ========================================
# TEST 13: INVALID FAULT MODE
# ========================================

def test_invalid_fault_mode(api):

    response = api.put(
        "/faults",
        json={
            "path": "/products",
            "mode": "invalid_mode"
        }
    )

    assert response.status_code == 422


# ========================================
# TEST 14: INVALID DELAY VALUE
# ========================================

def test_invalid_delay(api):

    response = api.put(
        "/faults",
        json={
            "path": "/products",
            "mode": "delay",
            "delay_ms": -100
        }
    )

    assert response.status_code == 422


# ========================================
# TEST 15: EMPTY SESSION
# ========================================

def test_empty_session(api):

    response = api.post(
        "/sessions/replay",
        json={
            "request_ids": [],
            "stop_on_error": False
        }
    )

    assert response.status_code == 422


# ========================================
# TEST 16: OVERSIZED REQUEST
# ========================================

def test_oversized_request(api):

    large_body = "A" * (65 * 1024)

    response = api.post(
        "/proxy/orders",
        content=large_body,
        headers={
            "Content-Type": "text/plain"
        }
    )

    assert response.status_code == 413

    assert response.json()["detail"] == \
        "Request body too large"

    # Rejected requests must not enter history

    assert api.get("/history").json() == []


# ========================================
# TEST 17: SECURITY HEADERS
# ========================================

def test_security_headers(api):

    response = api.get("/history")

    assert response.headers["Cache-Control"] == \
        "no-store"

    assert response.headers["X-Content-Type-Options"] == \
        "nosniff"


# ========================================
# TEST 18: DATABASE WAL MODE
# ========================================

def test_database_wal(api):

    from contextlib import closing

    with closing(database.get_connection()) as conn:

        result = conn.execute(
            "PRAGMA journal_mode"
        ).fetchone()

        assert result[0].lower() == "wal"
