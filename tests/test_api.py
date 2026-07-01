from pathlib import Path

import pytest

from src.provenance_guard import create_app
from tests.test_signals import AI_STYLE_TEXT, FORMAL_BORDERLINE_TEXT, HUMAN_STYLE_TEXT


@pytest.fixture()
def app(tmp_path: Path):
    return create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "test.db"),
            "SUBMISSION_RATE_LIMITS": "100 per minute",
        }
    )


@pytest.fixture()
def client(app):
    return app.test_client()


def submit(client, text: str, creator_id: str = "creator-1"):
    return client.post(
        "/api/v1/submissions",
        json={"creator_id": creator_id, "text": text},
    )


def test_submission_returns_structured_attribution(client) -> None:
    response = submit(client, AI_STYLE_TEXT)
    assert response.status_code == 201
    body = response.get_json()
    assert body["content_id"]
    assert body["attribution"] == "likely_ai"
    assert 0.72 <= body["ai_likelihood"] <= 1.0
    assert 0.5 <= body["confidence"] <= 1.0
    assert body["transparency_label"].startswith("AI authorship likely:")
    assert len(body["signals"]) == 3
    assert all("score" in signal and "explanation" in signal for signal in body["signals"])


def test_confidence_and_labels_vary(client) -> None:
    human = submit(client, HUMAN_STYLE_TEXT, "creator-human").get_json()
    uncertain = submit(client, FORMAL_BORDERLINE_TEXT, "creator-formal").get_json()
    assert human["attribution"] == "likely_human"
    assert uncertain["attribution"] == "uncertain"
    assert human["transparency_label"] != uncertain["transparency_label"]
    assert human["confidence"] - uncertain["confidence"] > 0.25


def test_appeal_updates_status_and_audit_log(client) -> None:
    original = submit(client, AI_STYLE_TEXT, "appealing-creator").get_json()
    appeal = client.post(
        "/api/v1/appeals",
        json={
            "content_id": original["content_id"],
            "creator_id": "appealing-creator",
            "creator_reasoning": "I wrote this paragraph myself for a formal class assignment.",
        },
    )
    assert appeal.status_code == 201
    assert appeal.get_json()["status"] == "under_review"

    refreshed = client.get(f"/api/v1/submissions/{original['content_id']}").get_json()
    assert refreshed["status"] == "under_review"
    assert refreshed["appeal_reasoning"].startswith("I wrote")

    entries = client.get("/api/v1/audit-log").get_json()["entries"]
    assert len(entries) == 2
    assert {entry["event_type"] for entry in entries} == {"classification", "appeal_submitted"}
    appeal_entry = next(entry for entry in entries if entry["event_type"] == "appeal_submitted")
    assert appeal_entry["status"] == "under_review"
    assert appeal_entry["appeal_reasoning"]
    assert len(appeal_entry["signals"]) == 3


def test_only_original_creator_can_appeal(client) -> None:
    original = submit(client, AI_STYLE_TEXT, "owner").get_json()
    response = client.post(
        "/api/v1/appeals",
        json={
            "content_id": original["content_id"],
            "creator_id": "someone-else",
            "creator_reasoning": "I want to appeal content that is not mine.",
        },
    )
    assert response.status_code == 403
    assert response.get_json()["error"] == "creator_mismatch"


def test_rate_limit_returns_json_429(tmp_path: Path) -> None:
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "limited.db"),
            "SUBMISSION_RATE_LIMITS": "3 per minute",
        }
    )
    client = app.test_client()
    statuses = [submit(client, AI_STYLE_TEXT, f"creator-{index}").status_code for index in range(4)]
    assert statuses == [201, 201, 201, 429]
    body = submit(client, AI_STYLE_TEXT, "creator-extra").get_json()
    assert body["error"] == "rate_limit_exceeded"


def test_validation_errors_are_structured(client) -> None:
    response = client.post("/api/v1/submissions", json={"creator_id": "x", "text": "short"})
    assert response.status_code == 400
    assert response.get_json()["error"] == "invalid_text"
