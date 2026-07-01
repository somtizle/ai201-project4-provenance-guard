from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.provenance_guard import create_app
from tests.test_signals import AI_STYLE_TEXT, FORMAL_BORDERLINE_TEXT, HUMAN_STYLE_TEXT

DEMO_DIR = Path(__file__).resolve().parent


def write_json(name: str, value) -> None:
    (DEMO_DIR / name).write_text(json.dumps(value, indent=2), encoding="utf-8")


def build_demo_evidence() -> None:
    database_path = DEMO_DIR / "demo.db"
    if database_path.exists():
        database_path.unlink()

    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(database_path),
            "SUBMISSION_RATE_LIMITS": "100 per minute",
        }
    )
    client = app.test_client()
    samples = [
        ("high_ai_case", "creator-ai", AI_STYLE_TEXT),
        ("high_human_case", "creator-human", HUMAN_STYLE_TEXT),
        ("lower_confidence_case", "creator-formal", FORMAL_BORDERLINE_TEXT),
    ]
    submissions = {}
    for key, creator_id, text in samples:
        response = client.post(
            "/api/v1/submissions",
            json={"creator_id": creator_id, "text": text},
        )
        submissions[key] = {"http_status": response.status_code, "response": response.get_json()}

    appealed = submissions["high_ai_case"]["response"]
    appeal_response = client.post(
        "/api/v1/appeals",
        json={
            "content_id": appealed["content_id"],
            "creator_id": "creator-ai",
            "creator_reasoning": (
                "I wrote this formal paragraph myself and can provide revision history from my editor."
            ),
        },
    )
    audit_log = client.get("/api/v1/audit-log?limit=10").get_json()
    appeals_queue = client.get("/api/v1/appeals").get_json()

    write_json(
        "workflow_evidence.json",
        {
            "submissions": submissions,
            "appeal": {"http_status": appeal_response.status_code, "response": appeal_response.get_json()},
            "appeals_queue": appeals_queue,
        },
    )
    write_json("audit_log_sample.json", audit_log)

    rate_database = DEMO_DIR / "rate_limit.db"
    if rate_database.exists():
        rate_database.unlink()
    rate_app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(rate_database),
            "SUBMISSION_RATE_LIMITS": "10 per minute;100 per day",
        }
    )
    rate_client = rate_app.test_client()
    attempts = []
    for index in range(1, 12):
        response = rate_client.post(
            "/api/v1/submissions",
            json={
                "creator_id": "rate-limit-demo",
                "text": f"This is valid rate limit demonstration submission number {index} with enough text.",
            },
        )
        attempts.append(
            {
                "attempt": index,
                "http_status": response.status_code,
                "error": (response.get_json() or {}).get("error"),
            }
        )
    write_json(
        "rate_limit_evidence.json",
        {
            "configured_limits": "10 per minute;100 per day",
            "attempts": attempts,
        },
    )

    database_path.unlink(missing_ok=True)
    rate_database.unlink(missing_ok=True)
    print("Generated workflow_evidence.json, audit_log_sample.json, and rate_limit_evidence.json")


if __name__ == "__main__":
    build_demo_evidence()
