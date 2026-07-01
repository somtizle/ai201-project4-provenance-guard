from src.provenance_guard.scoring import TRANSPARENCY_LABELS, combine_signals
from src.provenance_guard.signals import run_signals

AI_STYLE_TEXT = (
    "Artificial intelligence represents a transformative paradigm shift in modern society. "
    "It is important to note that while the benefits of AI are numerous, it is equally "
    "essential to consider the ethical implications. Furthermore, stakeholders across "
    "various sectors must collaborate to ensure responsible deployment."
)

HUMAN_STYLE_TEXT = (
    "ok so i finally tried that new ramen place downtown and honestly? underwhelming. "
    "the broth was fine but they put WAY too much sodium in it and i was thirsty for like "
    "three hours after. my friend got the spicy version and said it was better. probably "
    "won't go back unless someone drags me there"
)

FORMAL_BORDERLINE_TEXT = (
    "The relationship between monetary policy and asset price inflation has been extensively "
    "studied in the literature. Central banks face a fundamental tension between their mandate "
    "for price stability and the unintended consequences of prolonged low interest rates on "
    "equity and real estate valuations."
)


def classify(text: str):
    return combine_signals(run_signals(text))


def test_three_signals_are_visible_and_weighted() -> None:
    decision = classify(AI_STYLE_TEXT)
    names = {signal["name"] for signal in decision.signals}
    assert names == {
        "semantic_template",
        "stylometric_uniformity",
        "predictability_repetition",
    }


def test_clear_cases_and_uncertainty_separate() -> None:
    ai = classify(AI_STYLE_TEXT)
    human = classify(HUMAN_STYLE_TEXT)
    borderline = classify(FORMAL_BORDERLINE_TEXT)

    assert ai.attribution == "likely_ai"
    assert human.attribution == "likely_human"
    assert borderline.attribution == "uncertain"
    assert human.confidence - borderline.confidence > 0.25
    assert ai.ai_likelihood - human.ai_likelihood > 0.55


def test_transparency_labels_are_exact_and_distinct() -> None:
    decisions = {
        classify(AI_STYLE_TEXT).transparency_label,
        classify(HUMAN_STYLE_TEXT).transparency_label,
        classify(FORMAL_BORDERLINE_TEXT).transparency_label,
    }
    assert decisions == set(TRANSPARENCY_LABELS.values())
