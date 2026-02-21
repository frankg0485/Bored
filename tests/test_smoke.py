from __future__ import annotations

from pathlib import Path


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_end_to_end_flow(client):
    source = str(Path("sample_data/events.json").resolve())

    ingest_response = client.post(
        "/admin/ingest",
        json={"source": source, "source_name": "sample", "build_index": True},
    )
    assert ingest_response.status_code == 200
    ingest_payload = ingest_response.get_json()
    assert ingest_payload["ingest"]["inserted"] >= 1
    assert ingest_payload["index"]["indexed"] >= 1

    user_response = client.post(
        "/user/interests",
        json={
            "user_id": "u1",
            "text": "I like jazz music and galleries",
            "tags": ["music", "art"],
        },
    )
    assert user_response.status_code == 200
    user_payload = user_response.get_json()
    assert user_payload["user_id"] == "u1"
    assert "music" in user_payload["categories"]

    plan_request = {"user_id": "u1", "k": 3, "days_ahead": 3650, "budget_max": 100}
    plan_a = client.post("/plan", json=plan_request)
    plan_b = client.post("/plan", json=plan_request)

    assert plan_a.status_code == 200
    assert plan_b.status_code == 200

    plan_a_payload = plan_a.get_json()
    plan_b_payload = plan_b.get_json()
    assert plan_a_payload["results"]
    assert len(plan_a_payload["results"]) == 3
    assert [r["event_id"] for r in plan_a_payload["results"]] == [
        r["event_id"] for r in plan_b_payload["results"]
    ]
    assert any(
        not set(result["event"]["categories"]).intersection({"music", "art"})
        for result in plan_a_payload["results"]
    )

    ignored_event_id = plan_a_payload["results"][0]["event_id"]

    feedback_response = client.post(
        "/feedback",
        json={"user_id": "u1", "event_id": ignored_event_id, "action": "ignore"},
    )
    assert feedback_response.status_code == 200

    plan_after_feedback = client.post("/plan", json=plan_request)
    assert plan_after_feedback.status_code == 200
    new_ids = [r["event_id"] for r in plan_after_feedback.get_json()["results"]]
    assert ignored_event_id not in new_ids
