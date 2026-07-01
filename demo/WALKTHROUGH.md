# Portfolio Walkthrough Script

Target length: 2–3 minutes.

## Before Recording

Terminal 1:

```bash
cd /Users/somtee/codepath_1/provenance-guard
source .venv/bin/activate
python app.py
```

Terminal 2:

```bash
cd /Users/somtee/codepath_1/provenance-guard
```

Keep `README.md`, `demo/workflow_evidence.json`, and `demo/audit_log_sample.json` open.

## 0:00–0:25 — Explain The Product

Say:

> Provenance Guard is a backend for creative-writing platforms. It does not claim to prove authorship. It combines three writing-pattern signals, communicates uncertainty in plain language, records decisions, and lets the original creator appeal.

Show the Architecture section in `planning.md`.

## 0:25–1:05 — Submit And Explain Signals

Use the submission curl command from README. In the JSON response, point to:

- `attribution`
- `confidence`
- `transparency_label`
- `semantic_template`
- `stylometric_uniformity`
- `predictability_repetition`

Say:

> The three signals measure different properties: formulaic semantic framing, statistical writing uniformity, and mechanical repetition. The score is an estimate and the individual signals remain visible for accountability.

## 1:05–1:30 — Show Confidence Differences

Open `demo/workflow_evidence.json` and show:

- Human case: `likely_human`, confidence `0.8891`.
- Formal case: `uncertain`, confidence `0.5500`.
- AI-style case: `likely_ai`, confidence `0.7231`.

Say:

> Formal prose stays uncertain because false AI accusations are more harmful than missed AI assistance. The system requires an AI-likelihood of at least 0.72 before showing the AI-likely label.

## 1:30–1:55 — Appeal

Show the appeal response in `demo/workflow_evidence.json`:

- Creator reasoning is present.
- `appeal_received` is true.
- Status is `under_review`.

Then show `demo/audit_log_sample.json`, where the original classification and `appeal_submitted` event share the same content ID.

## 1:55–2:15 — Rate Limit

Open `demo/rate_limit_evidence.json`. Show attempts 1–10 returning 201 and attempt 11 returning 429 with `rate_limit_exceeded`.

Say:

> Ten submissions per minute allows realistic draft checking, while one hundred per day makes automated bulk probing more expensive.

## 2:15–2:40 — Limitations And Close

Show README Known Limitations and say:

> Repetitive poetry can look mechanically generated, while formal academic prose can look overly uniform. Edited AI text can also imitate personal writing. That is why the labels say estimate, not proof, and why appeals are a first-class workflow.

Finish by showing `9 passed` from:

```bash
make test
```
