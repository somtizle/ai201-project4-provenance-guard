# Provenance Guard

Provenance Guard is a runnable Flask backend that helps creative-sharing platforms communicate uncertainty about text authorship. A submission is analyzed by three independent local signals, assigned an uncertainty-aware attribution, given a plain-language transparency label, and recorded in SQLite. Creators can appeal a result, which changes the content status to `under_review` and creates a linked audit event.

This system estimates writing patterns; it does not prove who wrote a work. Its wide uncertain range and appeals workflow reflect the fact that falsely labeling human work as AI-generated can harm a creator.

## Rubric Evidence

Committed, reproducible evidence lives in:

- [`demo/workflow_evidence.json`](demo/workflow_evidence.json): three submissions, different confidence levels, all signal scores, appeal response, and review queue.
- [`demo/audit_log_sample.json`](demo/audit_log_sample.json): four structured events, including an appeal beside its original classification.
- [`demo/rate_limit_evidence.json`](demo/rate_limit_evidence.json): ten successful requests followed by HTTP 429.
- [`tests/`](tests): nine automated tests covering labels, confidence, endpoint structure, appeals, audit logging, validation, and rate limiting.
- [`RUBRIC_CHECKLIST.md`](RUBRIC_CHECKLIST.md): point-by-point evidence map.
- [`demo/WALKTHROUGH.md`](demo/WALKTHROUGH.md): timed recording script with exact screens and narration.

Regenerate all evidence with:

```bash
make demo
```

## Architecture Overview

A client sends text and a creator ID to `POST /api/v1/submissions`. Flask-Limiter checks the caller's request budget, then the semantic-template, stylometric-uniformity, and predictability signals each return a score with metrics and a readable explanation. The scoring layer applies documented weights, maps the combined AI-likelihood to `likely_ai`, `uncertain`, or `likely_human`, selects the exact transparency label, and stores the submission plus an immutable audit event in SQLite.

An appeal sends the content ID, creator ID, and creator reasoning to `POST /api/v1/appeals`. The service verifies ownership, changes status to `under_review`, and appends an `appeal_submitted` audit event that preserves the original result and signal details. The complete diagram and pre-implementation decisions are in [`planning.md`](planning.md).

## Detection Pipeline

The project implements the ensemble-detection stretch feature with three visible signals.

| Signal | Weight | What it measures | What it misses |
|---|---:|---|---|
| Semantic template | 60% | Formulaic transitions, symmetrical framing, abstract AI-associated phrasing, impersonal explanation, and counter-signals such as personal details, slang, and contractions. | Polished formal human writing can look templated; edited AI text can add personal details and appear human. |
| Stylometric uniformity | 25% | Sentence-length variance, vocabulary diversity, punctuation/casing variation, and contraction rate. | Short work has too little evidence; academic prose and intentionally regular poetry can be structurally uniform. |
| Predictability and repetition | 15% | Repeated sentence openings, repeated three-word sequences, formal connective reuse, and repeated content words. | Poems, refrains, choruses, and rhetorical repetition may be intentional rather than generated. |

Every submission response and audit event shows each signal's `score`, `explanation`, and measured `metrics`. The ensemble is therefore inspectable instead of exposing only a final number.

## Confidence And Uncertainty

The combined AI-likelihood is:

```text
0.60 × semantic_template
+ 0.25 × stylometric_uniformity
+ 0.15 × predictability_repetition
```

For texts under 40 words, the two statistical signals are pulled toward neutral because a short sample cannot support stable structural measurements. Attribution thresholds are deliberately conservative:

| AI-likelihood | Attribution |
|---|---|
| `0.72–1.00` | `likely_ai` |
| `0.29–0.71` | `uncertain` |
| `0.00–0.28` | `likely_human` |

Confidence describes how far the result lies from neutral, not a probability of guilt:

```text
confidence = 0.50 + abs(ai_likelihood - 0.50)
```

I validated calibration with five deliberately different inputs and locked the behavior into tests. The casual personal case is high-confidence human (`0.8891`), while formal prose is uncertain at only `0.5500`. The templated AI-style case crosses the conservative AI threshold at `0.7231`.

| Case | Attribution | AI-likelihood | Confidence |
|---|---|---:|---:|
| Generic, heavily templated AI-style paragraph | `likely_ai` | 0.7231 | 0.7231 |
| Casual first-person ramen review | `likely_human` | 0.1109 | 0.8891 |
| Formal monetary-policy paragraph | `uncertain` | 0.4500 | 0.5500 |

These actual results are in [`demo/workflow_evidence.json`](demo/workflow_evidence.json). They demonstrate meaningful variation rather than a constant confidence value.

## Transparency Labels

The API returns one of these exact plain-language strings:

| Variant | Exact label text |
|---|---|
| High-confidence AI | **"AI authorship likely: Multiple writing patterns resemble AI-generated text. This is an estimate, not proof, and the creator can appeal."** |
| Uncertain | **"Authorship unclear: The available signals disagree or are not strong enough to determine whether AI was involved. Treat this work as unverified."** |
| High-confidence human | **"Human authorship likely: The writing shows varied, personal patterns more often associated with human work. This is an estimate, not proof."** |

The uncertain case differs in both wording and meaning, not merely in the numeric score.

## API

### Submit Content

`POST /api/v1/submissions`

```bash
curl -s -X POST http://127.0.0.1:5055/api/v1/submissions \
  -H "Content-Type: application/json" \
  -d '{
    "creator_id": "writer-123",
    "text": "Artificial intelligence represents a transformative paradigm shift in modern society. It is important to note that while the benefits of AI are numerous, it is equally essential to consider the ethical implications. Furthermore, stakeholders across various sectors must collaborate to ensure responsible deployment."
  }' | python -m json.tool
```

Representative structured response:

```json
{
  "content_id": "60e9e9e0-e2e4-4f23-90de-7d0f54efb737",
  "creator_id": "writer-123",
  "attribution": "likely_ai",
  "ai_likelihood": 0.7231,
  "confidence": 0.7231,
  "status": "classified",
  "transparency_label": "AI authorship likely: Multiple writing patterns resemble AI-generated text. This is an estimate, not proof, and the creator can appeal.",
  "signals": [
    {"name": "semantic_template", "score": 0.9, "explanation": "Found 8 formulaic phrase(s), 1 balanced framing pattern(s), and 0 personal/casual marker(s)."},
    {"name": "stylometric_uniformity", "score": 0.5704, "explanation": "Sentence-length uniformity is 0.53; vocabulary diversity is 0.88; expressive punctuation/casing count is 1."},
    {"name": "predictability_repetition", "score": 0.27, "explanation": "Found 0 repeated sentence opening(s), 0 repeated trigram(s), and 1 formal connective occurrence(s)."}
  ],
  "created_at": "2026-07-01T01:34:14.816Z"
}
```

The real response includes a `metrics` object under every signal and is preserved in the committed demo evidence.

### Appeal A Decision

`POST /api/v1/appeals`

```bash
curl -s -X POST http://127.0.0.1:5055/api/v1/appeals \
  -H "Content-Type: application/json" \
  -d '{
    "content_id": "PASTE_CONTENT_ID",
    "creator_id": "writer-123",
    "creator_reasoning": "I wrote this myself and can provide timestamped revision history from my editor."
  }' | python -m json.tool
```

Actual response shape:

```json
{
  "appeal_received": true,
  "content_id": "60e9e9e0-e2e4-4f23-90de-7d0f54efb737",
  "creator_reasoning": "I wrote this formal paragraph myself and can provide revision history from my editor.",
  "message": "Appeal received. The attribution decision is now under human review.",
  "status": "under_review"
}
```

Only the original `creator_id` may appeal. The creator's reasoning is visible in both `GET /api/v1/appeals` and the audit log.

### Read Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /health` | Service status, active limits, weights, and thresholds. |
| `GET /api/v1/submissions/<content_id>` | Current attribution and review status for one submission. |
| `GET /api/v1/audit-log?limit=50` | Most recent structured classification and appeal events. |
| `GET /api/v1/appeals` | Current human-review queue with creator reasoning. |

## Appeals Workflow

An appeal requires the content ID, matching creator ID, and at least 10 characters of reasoning. SQLite updates the submission to `under_review`, but it does not erase or overwrite the original attribution. Instead, it adds a second immutable event containing the original result, confidence, signal scores, appeal timestamp, and creator reasoning. This allows a reviewer to understand both the automated decision and the creator's objection.

The committed workflow evidence shows:

1. Original classification: `likely_ai`, confidence `0.7231`, status `classified`.
2. Creator reasoning: "I wrote this formal paragraph myself and can provide revision history from my editor."
3. Appeal response: HTTP 201 and status `under_review`.
4. Review queue: the appealed content and reasoning remain visible.

## Rate Limiting

The submission endpoint allows **10 requests per minute and 100 requests per day per remote address**. Ten per minute accommodates a writer checking several excerpts or draft revisions. One hundred per day supports an unusually active creator while discouraging automated bulk probing and request floods. Appeals are not rate-limited by this submission budget because blocking a creator's challenge would worsen the impact of a false positive.

The limiter uses in-memory storage for this local project. Production deployment would use shared Redis storage so limits remain consistent across workers.

Actual committed test output:

```text
attempts 1–10: HTTP 201
attempt 11:    HTTP 429, error="rate_limit_exceeded"
```

See [`demo/rate_limit_evidence.json`](demo/rate_limit_evidence.json) for all eleven structured attempts.

## Audit Log

SQLite stores immutable JSON-compatible events. The public log endpoint omits the submitted creative text but includes attribution, AI-likelihood, confidence, timestamp, status, all three signal results, and appeal reasoning when present.

The committed sample has four entries:

| Timestamp | Event | Attribution | Confidence | Status | Appeal |
|---|---|---|---:|---|---|
| `2026-07-01T01:34:14.816Z` | classification | `likely_ai` | 0.7231 | `classified` | — |
| `2026-07-01T01:34:14.817Z` | classification | `likely_human` | 0.8891 | `classified` | — |
| `2026-07-01T01:34:14.818Z` | classification | `uncertain` | 0.5500 | `classified` | — |
| `2026-07-01T01:34:14.819Z` | appeal_submitted | `likely_ai` | 0.7231 | `under_review` | Creator supplied revision-history reasoning. |

The full structured entries and signal details are in [`demo/audit_log_sample.json`](demo/audit_log_sample.json).

## Installation

Requires Python 3.11 or newer.

```bash
cd /Users/somtee/codepath_1/provenance-guard
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

The API runs at `http://127.0.0.1:5055`. Open that URL to see the route index or use `http://127.0.0.1:5055/health` for service status. Port 5055 is used because macOS Control Center/AirPlay commonly occupies port 5000 and returns an unrelated HTTP 403 page.

Run tests:

```bash
pytest
```

Or use the Makefile:

```bash
make install
make test
make demo
make run
```

No external API key is required. The detector is intentionally local and deterministic so the same text produces reproducible evidence during grading.

## Project Structure

```text
provenance-guard/
├── app.py
├── planning.md
├── README.md
├── requirements.txt
├── demo/
│   ├── generate_evidence.py
│   ├── workflow_evidence.json
│   ├── audit_log_sample.json
│   └── rate_limit_evidence.json
├── src/provenance_guard/
│   ├── app.py
│   ├── scoring.py
│   ├── signals.py
│   └── storage.py
└── tests/
    ├── test_api.py
    └── test_signals.py
```

## Known Limitations

- **Repetitive poetry and lyrics:** a human-written poem with a refrain can raise the predictability score because repeated openings and phrases are exactly what that signal measures. Short-text neutralization may keep it uncertain, but cannot understand artistic intent.
- **Formal academic prose:** a human essay may use restrained punctuation, uniform sentences, impersonal phrasing, and balanced transitions. Those properties raise the semantic and stylometric scores, so the system may return uncertain or likely AI.
- **Heavily edited AI text:** adding slang, contractions, first-person memories, and varied sentence rhythm suppresses all three local signals. The detector may then report likely human.
- **Language coverage:** marker lists and contractions are English-specific. Non-English text or code-switching does not receive a reliable attribution.
- **Rate-limit storage:** in-memory limits reset when the process restarts and are not shared between workers.

These limitations are why the API says "estimate, not proof" and provides an appeal rather than making moderation decisions automatically.

## Spec Reflection

The spec's exact thresholds and label strings prevented implementation drift: tests compare the API output against all three planned messages, and the appeal event preserves the planned original-decision fields. The architecture diagram also made it clear that logging must happen after label generation so the event records the same label returned to the client.

The first draft weighted the semantic signal at 45%. Calibration showed that the course's clearly templated AI-style example still scored only `0.659`, inside the uncertain band, even with eight formulaic markers. I revised the ensemble to 60% semantic, 25% stylometric, and 15% predictability, then updated the planning document before final tests. That changed the sample to `0.7231` while formal human prose stayed uncertain at `0.4500` AI-likelihood.

## AI Usage

### 1. API And Storage Skeleton

I directed an AI coding tool to use the Detection Signals section and Architecture diagram from `planning.md` to generate a Flask application-factory structure, SQLite tables, and the submission route contract. It produced the route/repository split and initial schema. I revised the output to add creator ownership checks, omit creative text from the public audit log, return structured JSON errors, and use immutable classification-plus-appeal events rather than overwriting the original result.

### 2. Signal And Scoring Implementation

I directed the AI tool to implement the three signal functions from the Detection Signals and Uncertainty sections, including separate score explanations and short-text handling. It produced the first weighted combination. I overrode the initial 45/35/20 weights after calibration showed the high-AI fixture remained uncertain; I changed them to 60/25/15, retained the conservative `0.28/0.72` thresholds, and added regression tests for all three label variants.

### 3. Production Verification

I directed the AI tool to implement the exact transparency strings, appeal endpoint, Flask-Limiter configuration, and evidence generator from the Production Layer plan. I revised the generated behavior so a mismatched creator receives HTTP 403, the 429 response is JSON rather than Flask's HTML page, and committed evidence is regenerated from Flask's real test client instead of being manually written.

## Portfolio Walkthrough Checklist

For the requested short video, show these items in order:

1. Start the server with `make run`.
2. Submit the AI-style sample and point out `attribution`, `confidence`, label text, and all three signal scores.
3. Submit the human and formal samples to show confidence `0.8891` versus `0.5500` and different labels.
4. Appeal the first content ID and show the `under_review` response.
5. Open `/api/v1/audit-log` and show the original classification beside the appeal.
6. Show `demo/rate_limit_evidence.json`, where attempt 11 receives HTTP 429.
7. Briefly explain the false-positive bias, known poetry/formal-writing limitations, and why appeals exist.
