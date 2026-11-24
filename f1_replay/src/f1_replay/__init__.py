"""Final F1 replay application package."""

import re

# The single source of the version number. pyproject.toml, the main menu,
# Settings and the release workflow all read it from here.
#
# Stable:  "1.1.0"    -> release tag v1.1.0
# Beta:    "1.1.0b1"  -> release tag vb1.1.0     (first beta of 1.1.0)
#          "1.1.0b2"  -> release tag vb1.1.0.2   (second beta of 1.1.0)
#
# Betas are written "1.1.0b1" here because Python packaging requires that
# form; release_tag() turns it into the project's vb tag.
__version__ = "1.0.0b1"

# True only on a release/<major>.<minor> branch chosen for long-term support.
# The app then shows "LTS v1.0.4" instead of "v1.0.4". The git tag itself
# stays v1.0.4, because tags cannot contain spaces. Leave False on main.
LTS = False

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
