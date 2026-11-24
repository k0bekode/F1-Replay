import pytest

import f1_replay
from f1_replay import display_version, release_tag


@pytest.mark.parametrize(
    ("version", "tag"),
    [
        ("1.0.0", "v1.0.0"),
        ("2.13.4", "v2.13.4"),
        ("1.1.0b1", "vb1.1.0"),
        ("1.1.0b2", "vb1.1.0.2"),
        ("1.1.0b10", "vb1.1.0.10"),
    ],
)
def test_release_tag_matches_the_project_tag_format(version: str, tag: str) -> None:
    assert release_tag(version) == tag


@pytest.mark.parametrize("version", ["1.1", "1.1.0-beta.1", "v1.0.0", "1.1.0b0", "1.1.0rc1"])
def test_release_tag_rejects_versions_outside_the_scheme(version: str) -> None:
    with pytest.raises(ValueError):
        release_tag(version)


@pytest.mark.parametrize(
    ("version", "lts", "shown"),
    [
        ("1.0.4", True, "LTS v1.0.4"),
        ("1.1.0", False, "v1.1.0"),
        ("1.1.0b1", False, "vb1.1.0"),
        ("1.1.0b2", True, "vb1.1.0.2"),  # a beta is never labelled LTS
    ],
)
def test_display_version_labels_only_stable_lts_versions(version: str, lts: bool, shown: str) -> None:
    assert display_version(version, lts=lts) == shown


def test_main_branch_is_not_marked_lts() -> None:
    # LTS is set only on a release/<major>.<minor> branch, never on main.
    assert f1_replay.LTS is False


def test_current_version_has_a_valid_release_tag() -> None:
    assert release_tag().startswith(("v", "vb"))
    assert release_tag() == release_tag(f1_replay.__version__)
