"""SVG loading helpers for features unsupported by SDL_image's SVG decoder. - Supported by AI"""

from __future__ import annotations

import copy
import io
from pathlib import Path
from xml.etree import ElementTree as ET

import pygame


# 
# - race_details.py ("from f1_replay.ui.svg_images import load_compatible_svg")
# - replay_pause.py ("from f1_replay.ui.svg_images import load_compatible_svg")
# - start_menu.py ("from f1_replay.ui.svg_images import load_compatible_svg")
# - start_race_popup.py ("from f1_replay.ui.svg_images import load_compatible_svg")


_SVG_NAMESPACE = "http://www.w3.org/2000/svg"
_XLINK_NAMESPACE = "http://www.w3.org/1999/xlink"
_USE_TAG = f"{{{_SVG_NAMESPACE}}}use"
_GROUP_TAG = f"{{{_SVG_NAMESPACE}}}g"
_XLINK_HREF = f"{{{_XLINK_NAMESPACE}}}href"


def load_compatible_svg(path: str | Path) -> pygame.Surface:
    """Load an SVG after expanding local ``<use>`` symbol references.

    SDL_image, which Pygame uses for SVG files, omits some common ``<use>``
    references. National flags frequently use them for stars and repeated
    emblems, so expand those references while preserving the source artwork.
    """
    svg_path = Path(path)
    try:
        svg_data = svg_path.read_bytes()
        expanded_data = expand_svg_uses(svg_data)
    except (OSError, ET.ParseError) as error:
        raise OSError(f"Unable to prepare SVG image: {svg_path}") from error
    return pygame.image.load(
        io.BytesIO(expanded_data),
        svg_path.name,
    ).convert_alpha()


def expand_svg_uses(svg_data: bytes) -> bytes:
    """Return SVG bytes with local ``<use href=\"#...\">`` nodes expanded."""
    root = ET.fromstring(svg_data)

    # Multiple passes support symbols that contain further use references.
    for _ in range(32):
        identifiers = {
            element_id: element
            for element in root.iter()
            if (element_id := element.get("id"))
        }
        parents = {child: parent for parent in root.iter() for child in parent}
        replacements = 0
        for use in list(root.iter(_USE_TAG)):
            href = use.get(_XLINK_HREF) or use.get("href")
            if not href or not href.startswith("#"):
                continue
            referenced = identifiers.get(href[1:])
            parent = parents.get(use)
            if referenced is None or parent is None:
                continue

            group = ET.Element(_GROUP_TAG)
            transform_parts: list[str] = []
            x_position = use.get("x")
            y_position = use.get("y")
            if x_position is not None or y_position is not None:
                transform_parts.append(
                    f"translate({x_position or '0'} {y_position or '0'})"
                )
            if use_transform := use.get("transform"):
                transform_parts.append(use_transform)
            if transform_parts:
                group.set("transform", " ".join(transform_parts))

            ignored_attributes = {
                "href",
                _XLINK_HREF,
                "x",
                "y",
                "transform",
                "id",
            }
            for name, value in use.attrib.items():
                if name not in ignored_attributes:
                    group.set(name, value)
            group.append(copy.deepcopy(referenced))

            child_index = list(parent).index(use)
            parent.remove(use)
            parent.insert(child_index, group)
            replacements += 1
        if replacements == 0:
            break

    ET.register_namespace("", _SVG_NAMESPACE)
    ET.register_namespace("xlink", _XLINK_NAMESPACE)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
