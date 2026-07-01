# Provenance Guard Planning

## Problem And Product Position

Provenance Guard is a backend service for a creative-writing platform. It does not claim to prove authorship. It estimates whether submitted text resembles AI-generated or human-written work, explains the signals behind that estimate, gives readers a plain-language transparency label, and gives creators a direct appeal path.

A false accusation is more harmful than missing some AI-assisted work. The system therefore uses a wide uncertain range, avoids punitive language, preserves each signal separately, and marks an appealed decision as `under_review` without automatically reclassifying it.

## API Contract

### `POST /api/v1/submissions`

Input:

```json
{
  "creator_id": "writer-123",
  "text": "A poem, story excerpt, or blog post"
}
```

Output includes a UUID `content_id`, attribution, confidence, AI-likelihood score, transparency label text, all individual signal results, timestamp, and status.

### `POST /api/v1/appeals`

Input includes `content_id`, `creator_id`, and `creator_reasoning`. The endpoint verifies that the creator owns the submission, changes its status to `under_review`, and writes an appeal event beside the original classification in the audit log.

### Read Endpoints

- `GET /api/v1/audit-log?limit=50` returns structured classification and appeal events.
- `GET /api/v1/appeals` returns the human-review queue.
- `GET /api/v1/submissions/<content_id>` returns the current submission decision and status.
- `GET /health` returns service health and the active submission limit.

## Detection Signals

The pipeline uses three independently motivated signals. Each returns an AI-likelihood score from 0 to 1 and a structured explanation.

### Semantic Template Signal, Weight 60%

This signal measures whether the prose relies on generic AI-associated framing: stock transitions such as "furthermore," symmetrical "on one hand/on the other hand" construction, broad abstract claims, repetitive conclusion language, and impersonal explanatory phrasing. It also lowers the score for personal memories, concrete sensory details, slang, contractions, and irregular first-person narration.

It captures formulaic semantic organization, but misses polished formal human writing and AI text that has been carefully rewritten with personal details.

### Stylometric Uniformity Signal, Weight 25%

This signal measures sentence-length uniformity, vocabulary diversity, punctuation regularity, contraction rate, casing variation, and sentence-complexity consistency. Very even sentence lengths and restrained punctuation raise AI-likelihood; irregular rhythm and informal variation lower it.

It captures structural regularity without needing to understand the topic. It misses short texts, intentionally minimalist writing, formal academic prose, and poetry whose structure is deliberately regular.

### Predictability And Repetition Signal, Weight 15%

This signal measures repeated sentence openings, repeated connective words, repeated three-word sequences, and excessive lexical reuse. Repetition can indicate templated generation, while varied sentence starts and less mechanical phrase reuse reduce the score.

It catches formulaic repetition that the other signals may overlook. It misses intentional refrains in poetry, choruses, rhetorical repetition, and sophisticated generated text with high lexical variety.

## Signal Combination

The raw ensemble score is:

```text
AI likelihood =
  0.60 * semantic_template_score
  + 0.25 * stylometric_uniformity_score
  + 0.15 * predictability_score
```

For text under 40 words, the stylometric and repetition signals are less reliable. Their scores are pulled 35% toward neutral (`0.50`) before combination. This prevents a very short poem or caption from receiving extreme attribution merely because there is too little evidence.

Confidence expresses distance from a neutral AI-likelihood of `0.50`:

```text
confidence = 0.50 + abs(ai_likelihood - 0.50)
```

Thus an AI-likelihood of `0.91` becomes 0.91 confidence in `likely_ai`, while an AI-likelihood of `0.18` becomes 0.82 confidence in `likely_human`. A score near `0.50` remains low confidence.

## Uncertainty Representation

| AI-likelihood | Attribution | Meaning |
|---|---|---|
| `0.72–1.00` | `likely_ai` | Multiple signals provide enough evidence to show the AI-likely label. |
| `0.29–0.71` | `uncertain` | Signals disagree, evidence is weak, or the text is too short. |
| `0.00–0.28` | `likely_human` | Multiple signals support varied or personal human-style writing. |

A confidence of 0.60 means the system has only modest evidence away from neutral. It must therefore remain `uncertain`; it is not interpreted as "60% proven AI."

## Transparency Labels

These strings are part of the API contract and must be returned verbatim.

### High-Confidence AI

> "AI authorship likely: Multiple writing patterns resemble AI-generated text. This is an estimate, not proof, and the creator can appeal."

### Uncertain

> "Authorship unclear: The available signals disagree or are not strong enough to determine whether AI was involved. Treat this work as unverified."

### High-Confidence Human

> "Human authorship likely: The writing shows varied, personal patterns more often associated with human work. This is an estimate, not proof."

## Appeals Workflow

Only the creator ID attached to a submission may appeal it. The creator supplies the content ID, their creator ID, and reasoning of at least 10 characters. The API verifies ownership, changes the submission status from `classified` to `under_review`, stores the reasoning, and appends an `appeal_submitted` event containing the original attribution, confidence, signal results, timestamp, and appeal text.

A human reviewer sees the content ID, creator, original text, original result, all signal explanations, appeal reasoning, original classification time, and appeal time through `GET /api/v1/appeals`. A repeated appeal keeps the content under review and appends a new appeal event so revised creator reasoning is not silently lost.

## Anticipated Edge Cases

1. **Repetitive poetry or song lyrics:** deliberate refrains can trigger the predictability signal and simple vocabulary can increase stylometric uniformity. Short-text neutralization and the uncertain band reduce, but do not remove, this risk.
2. **Formal academic writing by a human:** balanced paragraphs, consistent sentence length, and impersonal transitions can raise both semantic and stylometric scores. The system may mark this uncertain or likely AI despite human authorship.
3. **AI text edited with personal details:** slang, contractions, specific places, and first-person memories can suppress the semantic score, creating a false human result.
4. **Very short text:** two sentences do not provide enough stable stylometric evidence. The pipeline pulls weak signals toward neutral and should normally produce `uncertain`.

## Rate Limiting

`POST /api/v1/submissions` is limited to `10 per minute` and `100 per day` per remote address. A legitimate writer may test several drafts or split a long work into sections, so ten submissions per minute permits normal bursts. One hundred per day covers active creators while making automated bulk probing and denial-of-service attempts more expensive. Appeals and read endpoints are not part of this limit because blocking an appeal would amplify the harm of a false positive.

## Audit Log

SQLite stores immutable structured events. Every classification and appeal records event type, timestamp, content ID, creator ID, attribution, confidence, AI-likelihood, status, all signal outputs as JSON, and optional appeal reasoning. The API does not expose the submitted text in the general audit-log response, reducing unnecessary content disclosure.

## Architecture

```mermaid
flowchart LR
  A["POST /submissions: text + creator ID"] --> B["Rate limiter"]
  B --> C["Semantic template signal"]
  B --> D["Stylometric uniformity signal"]
  B --> E["Predictability signal"]
  C --> F["Weighted AI-likelihood + confidence"]
  D --> F
  E --> F
  F --> G["Attribution threshold"]
  G --> H["Plain-language transparency label"]
  H --> I["SQLite submission + audit event"]
  I --> J["Structured JSON response"]

  K["POST /appeals: content ID + creator reasoning"] --> L["Ownership and input validation"]
  L --> M["Status = under_review"]
  M --> N["SQLite appeal audit event"]
  N --> O["Appeal confirmation + review queue"]
```

The submission flow passes raw text to three independent detectors, combines their scores, selects an uncertainty-aware attribution and exact label, then stores both current state and an immutable audit event. The appeal flow verifies the creator, updates status, and appends a second event that retains the original decision beside the creator's reasoning.

## Validation Plan

- Submit a uniform, generic explanatory paragraph expected to score high for AI-likelihood.
- Submit a casual, irregular first-person review expected to score low.
- Submit formal human-style prose and a short poem expected to fall in the uncertain range.
- Confirm every response exposes the three signal scores and combined score.
- Submit an appeal and confirm status becomes `under_review` in both the submission and log.
- Send 11 rapid submissions from one address and confirm request 11 returns HTTP 429.
- Run unit and API tests against a temporary SQLite database.

## AI Tool Plan

### M3: Submission Endpoint And First Signal

I will provide the Detection Signals section and Architecture diagram to an AI coding tool and request an application-factory Flask skeleton, typed request validation, SQLite repository, `POST /api/v1/submissions`, and a standalone semantic-template signal. I will verify the signal directly with generic AI-style and personal human-style prose before wiring it into the endpoint.

### M4: Remaining Signals And Confidence

I will provide Detection Signals, Signal Combination, Uncertainty Representation, and the diagram. I will request standalone stylometric and predictability functions plus the exact weighted scoring rule. I will override any generated thresholds that do not match `0.28/0.72`, then verify all signal scores are visible and high/low inputs differ materially.

### M5: Production Layer

I will provide Transparency Labels, Appeals Workflow, Rate Limiting, Audit Log, and the diagram. I will request exact label mapping, creator ownership checks, `POST /api/v1/appeals`, a JSON 429 handler, and structured audit endpoints. I will verify all three exact label strings are reachable, an appeal changes status, and the audit log contains both the original classification and appeal.

## Stretch Feature Plan

Before implementation, I selected **ensemble detection** as a stretch feature. The third predictability/repetition signal uses a documented 15% weight and remains separately visible in API responses and audit records. I am not planning certificates, analytics, or multimodal support because they would broaden the project beyond the core attribution and appeals workflow.
