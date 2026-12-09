"""Final F1 replay application package."""

import re
from typing import NamedTuple

# The single source of the version number. pyproject.toml, the main menu,
# Settings and the release workflow all read it from here.
#
# Stable:  "1.1.0"    -> release tag v1.1.0
# Beta:    "1.1.0b1"  -> release tag vb1.1.0     (first beta of 1.1.0)
#          "1.1.0b2"  -> release tag vb1.1.0.2   (second beta of 1.1.0)
#
# Betas are written "1.1.0b1" here because Python packaging requires that
# form; release_tag() turns it into the project's vb tag.
__version__ = "1.3.1b1"

# True only on a release/<major>.<minor> branch chosen for long-term support.
# The app then shows "LTS v1.0.4" instead of "v1.0.4". The git tag itself
# stays v1.0.4, because tags cannot contain spaces. Leave False on main.
LTS = False

# The beta tester feedback form, opened by Settings > About > SEND FEEDBACK.
# Leave empty to hide the button.
FEEDBACK_FORM_URL = "https://docs.google.com/forms/d/e/1FAIpQLSf09BTSeoq_Qb0ib8zTi19JoWhPaWUGei8m2_IYtSVQN3rVcA/viewform"

_VERSION = re.compile(r"(\d+\.\d+\.\d+)(?:b(\d+))?")


def release_tag(version: str = __version__) -> str:
    """Return the release tag for ``version``: ``v1.1.0`` or ``vb1.1.0.2``."""

    match = _VERSION.fullmatch(version)
    if match is None:
        raise ValueError(
            f"Version {version!r} must look like 1.1.0 (stable) or 1.1.0b1 (beta)."
        )
    release, beta = match.groups()
    if beta is None:
        return f"v{release}"
    if int(beta) < 1:
        raise ValueError(f"Beta number in {version!r} must start at 1.")
    return f"vb{release}" if int(beta) == 1 else f"vb{release}.{beta}"


def display_version(version: str = __version__, lts: bool = LTS) -> str:
    """Return the version as people see it: ``LTS v1.0.4``, ``v1.1.0`` or ``vb1.1.0``.

    Only stable versions get the LTS label; a beta is never LTS.
    """

    tag = release_tag(version)
    return f"LTS {tag}" if lts and not tag.startswith("vb") else tag


class BuildName(NamedTuple):
    """A release's nickname and the accent colour it is shown in."""

    nickname: str
    colour: tuple[int, int, int]


# Each beta release is named after one of the best debuts in F1 history.
# Keyed by MAJOR.MINOR.0: every beta of 1.2.0 (vb1.2.0, vb1.2.0.2, ...) is
# Villeneuve, and a patch such as vb1.3.1 keeps the name of vb1.3.0.
BUILD_NAMES: dict[str, BuildName] = {
    # Giuseppe Farina won the first World Championship race (Silverstone 1950).
    "1.1.0": BuildName("Farina", (214, 32, 48)),       # Alfa Romeo red
    # Jacques Villeneuve took pole on his debut (Australia 1996).
    "1.2.0": BuildName("Villeneuve", (72, 140, 255)),  # Williams blue
    # Lewis Hamilton finished on the podium in his first nine races (2007).
    "1.3.0": BuildName("Hamilton", (200, 206, 214)),   # McLaren silver
}


def build_name(version: str = __version__) -> BuildName | None:
    """Return the nickname and colour for ``version``, or None if it has none."""

    match = _VERSION.fullmatch(version)
    if match is None:
        raise ValueError(
            f"Version {version!r} must look like 1.1.0 (stable) or 1.1.0b1 (beta)."
        )
    major, minor, _patch = match.group(1).split(".")
    return BUILD_NAMES.get(f"{major}.{minor}.0")
