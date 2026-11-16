from f1_replay.models.replay_loading import ReplayLoadStage
from f1_replay.replay.loading_words import (
    COMPOSITION_WORDS,
    FINDING_WORDS,
    LOADING_WORDS,
    PROCESSING_WORDS,
    choose_loading_presentation,
)


def first(words):
    return words[0]


def test_one_label_is_selected_from_each_category() -> None:
    presentation = choose_loading_presentation(first)

    assert presentation.finding_label == FINDING_WORDS[0]
    assert presentation.loading_label == LOADING_WORDS[0]
    assert presentation.composition_label == COMPOSITION_WORDS[0]
    assert presentation.processing_label == PROCESSING_WORDS[0]


def test_empty_categories_use_direct_fallback_labels() -> None:
    presentation = choose_loading_presentation(
        first,
        finding_words=(),
        loading_words=(),
        composition_words=(),
        processing_words=(),
    )

    assert [
        presentation.label_for(stage) for stage in ReplayLoadStage.ordered()
    ] == ["Finding", "Loading", "Composing", "Processing"]


def test_every_category_contains_unique_nonempty_labels() -> None:
    for bank in (
        FINDING_WORDS,
        LOADING_WORDS,
        COMPOSITION_WORDS,
        PROCESSING_WORDS,
    ):
        assert len(bank) == len(set(bank))
        assert all(label.strip() for label in bank)
