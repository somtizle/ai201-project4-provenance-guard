from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .signals import SignalResult, clamp

SIGNAL_WEIGHTS = {
    "semantic_template": 0.60,
    "stylometric_uniformity": 0.25,
    "predictability_repetition": 0.15,
}

AI_THRESHOLD = 0.72
HUMAN_THRESHOLD = 0.28

TRANSPARENCY_LABELS = {
    "likely_ai": (
        "AI authorship likely: Multiple writing patterns resemble AI-generated text. "
        "This is an estimate, not proof, and the creator can appeal."
    ),
    "uncertain": (
        "Authorship unclear: The available signals disagree or are not strong enough to determine "
        "whether AI was involved. Treat this work as unverified."
    ),
    "likely_human": (
        "Human authorship likely: The writing shows varied, personal patterns more often associated "
        "with human work. This is an estimate, not proof."
    ),
}


@dataclass(frozen=True)
class AttributionDecision:
    attribution: str
    ai_likelihood: float
    confidence: float
    transparency_label: str
    signals: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "attribution": self.attribution,
            "ai_likelihood": round(self.ai_likelihood, 4),
            "confidence": round(self.confidence, 4),
            "transparency_label": self.transparency_label,
            "signals": self.signals,
        }


def combine_signals(results: list[SignalResult]) -> AttributionDecision:
    by_name = {result.name: result for result in results}
    missing = set(SIGNAL_WEIGHTS).difference(by_name)
    if missing:
        raise ValueError(f"Missing required signals: {sorted(missing)}")

    ai_likelihood = sum(by_name[name].score * weight for name, weight in SIGNAL_WEIGHTS.items())
    ai_likelihood = clamp(ai_likelihood)

    if ai_likelihood >= AI_THRESHOLD:
        attribution = "likely_ai"
    elif ai_likelihood <= HUMAN_THRESHOLD:
        attribution = "likely_human"
    else:
        attribution = "uncertain"

    confidence = clamp(0.5 + abs(ai_likelihood - 0.5), 0.5, 1.0)
    return AttributionDecision(
        attribution=attribution,
        ai_likelihood=ai_likelihood,
        confidence=confidence,
        transparency_label=TRANSPARENCY_LABELS[attribution],
        signals=[result.to_dict() for result in results],
    )
