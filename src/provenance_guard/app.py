from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from .scoring import AI_THRESHOLD, HUMAN_THRESHOLD, SIGNAL_WEIGHTS, combine_signals
from .signals import run_signals
from .storage import Repository


def error_response(code: str, message: str, status: int, **extra: Any):
    return jsonify({"error": code, "message": message, **extra}), status


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    load_dotenv()
    app = Flask(__name__)
    project_root = Path(__file__).resolve().parents[2]
    database_setting = os.getenv("DATABASE_PATH", "instance/provenance_guard.db")
    database_path = Path(database_setting)
    if not database_path.is_absolute():
        database_path = project_root / database_path

    app.config.from_mapping(
        DATABASE_PATH=str(database_path),
        SUBMISSION_RATE_LIMITS=os.getenv("SUBMISSION_RATE_LIMITS", "10 per minute;100 per day"),
        JSON_SORT_KEYS=False,
        TESTING=False,
    )
    if test_config:
        app.config.update(test_config)

    repository = Repository(app.config["DATABASE_PATH"])
    repository.initialize()
    app.extensions["repository"] = repository

    limiter = Limiter(
        key_func=get_remote_address,
        app=app,
        default_limits=[],
        storage_uri="memory://",
    )
    app.extensions["submission_limiter"] = limiter

    @app.errorhandler(429)
    def rate_limit_exceeded(error):
        return error_response(
            "rate_limit_exceeded",
            "Submission limit reached. Please wait before analyzing more work.",
            429,
            limit=str(error.description),
        )

    @app.get("/")
    def index():
        return jsonify(
            {
                "service": "Provenance Guard",
                "message": "API is running. Submit JSON text to POST /api/v1/submissions.",
                "endpoints": {
                    "health": "GET /health",
                    "submit": "POST /api/v1/submissions",
                    "appeal": "POST /api/v1/appeals",
                    "audit_log": "GET /api/v1/audit-log",
                    "appeals_queue": "GET /api/v1/appeals",
                },
            }
        )

    @app.get("/health")
    def health():
        return jsonify(
            {
                "status": "ok",
                "service": "provenance-guard",
                "submission_rate_limits": app.config["SUBMISSION_RATE_LIMITS"],
                "signal_weights": SIGNAL_WEIGHTS,
                "thresholds": {"likely_human_max": HUMAN_THRESHOLD, "likely_ai_min": AI_THRESHOLD},
            }
        )

    @app.post("/api/v1/submissions")
    @limiter.limit(lambda: app.config["SUBMISSION_RATE_LIMITS"])
    def submit_content():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return error_response("invalid_json", "Request body must be a JSON object.", 400)

        creator_id = payload.get("creator_id")
        text = payload.get("text")
        if not isinstance(creator_id, str) or not creator_id.strip() or len(creator_id.strip()) > 100:
            return error_response("invalid_creator_id", "creator_id must be a non-empty string up to 100 characters.", 400)
        if not isinstance(text, str) or len(text.strip()) < 20:
            return error_response("invalid_text", "text must contain at least 20 characters.", 400)
        if len(text) > 20000:
            return error_response("text_too_long", "text must not exceed 20,000 characters.", 413)

        decision = combine_signals(run_signals(text.strip())).to_dict()
        submission = repository.create_submission(creator_id.strip(), text.strip(), decision)
        return jsonify(submission), 201

    @app.get("/api/v1/submissions/<content_id>")
    def get_submission(content_id: str):
        submission = repository.get_submission(content_id)
        if submission is None:
            return error_response("content_not_found", "No submission exists for that content_id.", 404)
        return jsonify(submission)

    @app.post("/api/v1/appeals")
    def submit_appeal():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return error_response("invalid_json", "Request body must be a JSON object.", 400)

        content_id = payload.get("content_id")
        creator_id = payload.get("creator_id")
        reasoning = payload.get("creator_reasoning")
        if not isinstance(content_id, str) or not content_id.strip():
            return error_response("invalid_content_id", "content_id is required.", 400)
        if not isinstance(creator_id, str) or not creator_id.strip():
            return error_response("invalid_creator_id", "creator_id is required.", 400)
        if not isinstance(reasoning, str) or len(reasoning.strip()) < 10:
            return error_response(
                "invalid_reasoning",
                "creator_reasoning must contain at least 10 characters.",
                400,
            )

        try:
            submission = repository.submit_appeal(content_id.strip(), creator_id.strip(), reasoning.strip())
        except LookupError:
            return error_response("content_not_found", "No submission exists for that content_id.", 404)
        except PermissionError:
            return error_response("creator_mismatch", "Only the submitting creator may appeal this decision.", 403)

        return jsonify(
            {
                "appeal_received": True,
                "content_id": submission["content_id"],
                "status": submission["status"],
                "creator_reasoning": submission["appeal_reasoning"],
                "message": "Appeal received. The attribution decision is now under human review.",
            }
        ), 201

    @app.get("/api/v1/audit-log")
    def audit_log():
        raw_limit = request.args.get("limit", "50")
        try:
            limit = max(1, min(100, int(raw_limit)))
        except ValueError:
            return error_response("invalid_limit", "limit must be an integer between 1 and 100.", 400)
        entries = repository.list_audit_events(limit)
        return jsonify({"count": len(entries), "entries": entries})

    @app.get("/api/v1/appeals")
    def appeals_queue():
        appeals = repository.list_appeals()
        return jsonify({"count": len(appeals), "appeals": appeals})

    return app
