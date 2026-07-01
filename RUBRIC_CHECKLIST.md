# Provenance Guard Rubric Checklist

## Required Features: 25/25 Evidence Map

### Content Submission Endpoint: 3 points

- `POST /api/v1/submissions` accepts `creator_id` and `text`: `src/provenance_guard/app.py`.
- Structured response with attribution and confidence: `demo/workflow_evidence.json`.
- Exact transparency label included in the response: `demo/workflow_evidence.json` and README Transparency Labels.

### Multi-Signal Detection Pipeline: 2 points

- Three signals explain measured properties and blind spots: README Detection Pipeline.
- Individual scores, explanations, and metrics are visible: `demo/workflow_evidence.json`.

### Confidence Scoring With Uncertainty: 2 points

- High confidence `0.8891` and lower confidence `0.5500`: README Confidence And Uncertainty.
- Weights, formula, thresholds, short-text adjustment, and validation cases documented: planning.md and README.

### Transparency Label: 3 points

- All three exact strings are typed in README.
- All variants use non-technical language.
- High AI, uncertain, and high human results return different text in `demo/workflow_evidence.json`.

### Appeals Workflow: 2 points

- Appeal request includes creator reasoning: `demo/workflow_evidence.json`.
- Status changes to `under_review`; original classification and appeal are both in `demo/audit_log_sample.json`.

### Rate Limiting: 2 points

- Attempts 1–10 return 201 and attempt 11 returns 429: `demo/rate_limit_evidence.json`.
- Limits and writing-platform reasoning documented: README Rate Limiting.

### Audit Log: 3 points

- Four structured events with attribution, confidence, and timestamp: `demo/audit_log_sample.json`.
- JSON endpoint and SQLite storage are structured.
- One original classification plus its linked appeal are visible.

### planning.md: 4 points

- Three signals and weighting documented.
- Exact `0.28/0.72` uncertainty thresholds documented.
- Three exact label variants documented.
- Appeal flow, four edge cases, Architecture diagram, and M3/M4/M5 AI Tool Plan documented.

### README: 2 points

- Specific limitations cover repetitive poetry, academic prose, edited AI text, and non-English text.
- Spec reflection describes the real 45/35/20 to 60/25/15 calibration change.

### AI Usage: 2 points

- Three specific uses state the instruction, output, and revision/override.

## Stretch Feature: 1 Point

### Ensemble Detection

- Three independent signals use documented 60/25/15 weights.
- All three remain separately visible in API responses and logs.

## Verification

```bash
make test
make demo
```

Expected:

```text
9 passed
Generated workflow_evidence.json, audit_log_sample.json, and rate_limit_evidence.json
```
