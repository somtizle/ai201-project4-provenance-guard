from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from statistics import mean, pstdev
from typing import Any

WORD_RE = re.compile(r"[A-Za-z0-9']+")
SENTENCE_RE = re.compile(r"[^.!?]+[.!?]*")


@dataclass(frozen=True)
class SignalResult:
    name: str
    score: float
    explanation: str
    metrics: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "score": round(self.score, 4),
            "explanation": self.explanation,
            "metrics": self.metrics,
        }


def clamp(value: float, lower: float = 0.0, upper: float = 1.0) -> float:
    return max(lower, min(upper, value))


def words(text: str) -> list[str]:
    return [match.group(0).lower() for match in WORD_RE.finditer(text)]


def sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE_RE.findall(text) if part.strip()]


AI_TEMPLATE_MARKERS = (
    "it is important to note",
    "it is essential to",
    "in today's",
    "in conclusion",
    "furthermore",
    "moreover",
    "additionally",
    "ultimately",
    "stakeholders",
    "paradigm shift",
    "transformative",
    "ethical implications",
    "responsible deployment",
    "various sectors",
    "multifaceted",
    "delve into",
    "plays a crucial role",
    "cannot be overstated",
)

BALANCED_PAIRS = (
    ("on one hand", "on the other hand"),
    ("while", "equally"),
    ("benefits", "challenges"),
    ("advantages", "disadvantages"),
)

PERSONAL_MARKERS = (
    " i ",
    " my ",
    " me ",
    "weirdly",
    "honestly",
    "last night",
    "last week",
    "my friend",
    "my mom",
    "my dad",
    "downtown",
)

CASUAL_MARKERS = (
    "lol",
    "lmao",
    "idk",
    "ok so",
    "kinda",
    "sorta",
    "gonna",
    "way too",
    "honestly?",
    "tbh",
)


def semantic_template_signal(text: str) -> SignalResult:
    padded = f" {text.lower()} "
    template_hits = [marker for marker in AI_TEMPLATE_MARKERS if marker in padded]
    balanced_hits = [f"{left}/{right}" for left, right in BALANCED_PAIRS if left in padded and right in padded]
    personal_hits = [marker.strip() for marker in PERSONAL_MARKERS if marker in padded]
    casual_hits = [marker for marker in CASUAL_MARKERS if marker in padded]
    contraction_count = len(re.findall(r"\b\w+'(?:t|s|re|ve|ll|d|m)\b", padded))

    score = 0.42
    score += min(0.40, len(template_hits) * 0.075)
    score += min(0.16, len(balanced_hits) * 0.08)
    score -= min(0.24, len(personal_hits) * 0.055)
    score -= min(0.24, len(casual_hits) * 0.07)
    score -= min(0.10, contraction_count * 0.025)
    score = clamp(score)

    explanation = (
        f"Found {len(template_hits)} formulaic phrase(s), {len(balanced_hits)} balanced framing pattern(s), "
        f"and {len(personal_hits) + len(casual_hits)} personal/casual marker(s)."
    )
    return SignalResult(
        name="semantic_template",
        score=score,
        explanation=explanation,
        metrics={
            "template_markers": template_hits,
            "balanced_patterns": balanced_hits,
            "personal_markers": personal_hits,
            "casual_markers": casual_hits,
            "contractions": contraction_count,
        },
    )


def stylometric_uniformity_signal(text: str) -> SignalResult:
    token_list = words(text)
    sentence_list = sentences(text)
    lengths = [len(words(sentence)) for sentence in sentence_list if words(sentence)]
    token_count = len(token_list)

    if len(lengths) >= 2 and mean(lengths) > 0:
        coefficient_of_variation = pstdev(lengths) / mean(lengths)
        sentence_uniformity = 1.0 - clamp(coefficient_of_variation / 0.8)
    else:
        coefficient_of_variation = 0.0
        sentence_uniformity = 0.5

    type_token_ratio = len(set(token_list)) / token_count if token_count else 0.0
    vocabulary_smoothness = clamp((0.86 - type_token_ratio) / 0.42)
    expressive_punctuation = len(re.findall(r"[!?…]|\.{3,}", text))
    uppercase_words = sum(1 for token in WORD_RE.findall(text) if len(token) > 1 and token.isupper())
    punctuation_restraint = 1.0 - clamp((expressive_punctuation + uppercase_words) / 5.0)
    contraction_count = len(re.findall(r"\b\w+'(?:t|s|re|ve|ll|d|m)\b", text.lower()))
    contraction_absence = 1.0 - clamp(contraction_count / max(2.0, token_count / 25.0))

    score = (
        0.40 * sentence_uniformity
        + 0.20 * vocabulary_smoothness
        + 0.20 * punctuation_restraint
        + 0.20 * contraction_absence
    )
    score = clamp(score)
    explanation = (
        f"Sentence-length uniformity is {sentence_uniformity:.2f}; vocabulary diversity is "
        f"{type_token_ratio:.2f}; expressive punctuation/casing count is {expressive_punctuation + uppercase_words}."
    )
    return SignalResult(
        name="stylometric_uniformity",
        score=score,
        explanation=explanation,
        metrics={
            "word_count": token_count,
            "sentence_count": len(lengths),
            "sentence_length_mean": round(mean(lengths), 3) if lengths else 0.0,
            "sentence_length_cv": round(coefficient_of_variation, 3),
            "type_token_ratio": round(type_token_ratio, 3),
            "expressive_punctuation_or_caps": expressive_punctuation + uppercase_words,
            "contractions": contraction_count,
        },
    )


CONNECTIVES = (
    "furthermore",
    "moreover",
    "additionally",
    "however",
    "therefore",
    "consequently",
    "ultimately",
    "in conclusion",
)


def predictability_signal(text: str) -> SignalResult:
    token_list = words(text)
    sentence_list = sentences(text)
    sentence_starts = [" ".join(words(sentence)[:2]) for sentence in sentence_list if words(sentence)]
    start_counts = Counter(sentence_starts)
    repeated_starts = sum(count - 1 for count in start_counts.values() if count > 1)

    trigrams = [tuple(token_list[index : index + 3]) for index in range(max(0, len(token_list) - 2))]
    trigram_counts = Counter(trigrams)
    repeated_trigrams = sum(count - 1 for count in trigram_counts.values() if count > 1)
    connective_hits = sum(text.lower().count(marker) for marker in CONNECTIVES)

    lexical_counts = Counter(token for token in token_list if len(token) > 4)
    repeated_content_words = sum(count - 2 for count in lexical_counts.values() if count > 2)
    opportunity = max(1, len(sentence_list) + len(token_list) / 30)
    repetition_density = (repeated_starts * 1.5 + repeated_trigrams + repeated_content_words * 0.5) / opportunity

    score = 0.20
    score += min(0.35, connective_hits * 0.07)
    score += min(0.45, repetition_density * 0.28)
    score = clamp(score)
    explanation = (
        f"Found {repeated_starts} repeated sentence opening(s), {repeated_trigrams} repeated trigram(s), "
        f"and {connective_hits} formal connective occurrence(s)."
    )
    return SignalResult(
        name="predictability_repetition",
        score=score,
        explanation=explanation,
        metrics={
            "repeated_sentence_starts": repeated_starts,
            "repeated_trigrams": repeated_trigrams,
            "repeated_content_words": repeated_content_words,
            "formal_connectives": connective_hits,
            "repetition_density": round(repetition_density, 3),
        },
    )


def neutralize_short_text(score: float, token_count: int) -> float:
    if token_count >= 40:
        return score
    reliability = clamp(token_count / 40.0)
    adjustment = 0.35 * (1.0 - reliability)
    return score * (1.0 - adjustment) + 0.5 * adjustment


def run_signals(text: str) -> list[SignalResult]:
    semantic = semantic_template_signal(text)
    stylometric = stylometric_uniformity_signal(text)
    predictability = predictability_signal(text)
    token_count = len(words(text))

    adjusted_stylometric = SignalResult(
        name=stylometric.name,
        score=neutralize_short_text(stylometric.score, token_count),
        explanation=stylometric.explanation,
        metrics={**stylometric.metrics, "short_text_adjusted": token_count < 40},
    )
    adjusted_predictability = SignalResult(
        name=predictability.name,
        score=neutralize_short_text(predictability.score, token_count),
        explanation=predictability.explanation,
        metrics={**predictability.metrics, "short_text_adjusted": token_count < 40},
    )
    return [semantic, adjusted_stylometric, adjusted_predictability]
