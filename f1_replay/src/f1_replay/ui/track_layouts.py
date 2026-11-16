"""Season-aware track layout selection for the race card maps.

The white layout SVGs in ``Tracks/white`` follow the julesr0y/f1-circuits-svg
naming convention: ``track-N.svg`` where ``N`` is the *layout generation* for
that circuit (first layout used in Formula 1, second, and so on), NOT a season
number. This module resolves which layout generation was used for a given
season so the race cards can show the correct track shape for the year being
browsed.

The season ranges mirror the reference document
``assets/Tracks/TRACK_LAYOUT_SEASONS.md``.
"""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar


# 
# - race_details.py ("from f1_replay.ui.track_layouts import TrackLayouts")
# - race_details_data.py ("from f1_replay.ui.track_layouts import TrackLayouts")
# - replay_pause_context.py ("from f1_replay.ui.track_layouts import TrackLayouts")
# - start_menu.py ("from f1_replay.ui.track_layouts import TrackLayouts")


def parse_season_ranges(spec: str) -> list[tuple[int, int]]:
    """Parse a season spec such as ``2004-2009, 2011-2025`` into inclusive ranges."""
    ranges: list[tuple[int, int]] = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            start, end = (int(value) for value in part.split("-", 1))
        else:
            start = end = int(part)
        ranges.append((start, end))
    return ranges


class TrackLayouts:
    """Lookup table mapping Formula 1 circuits to their per-season layouts."""

    DETAILED_ASSETS: ClassVar[dict[str, str]] = {
        "austin": "Austin.avif",
        "bahrain": "Bahrain.avif",
        "baku": "Baku.avif",
        "catalunya": "Catalunya.avif",
        "hungaroring": "Budapest.avif",
        "imola": "Imola.avif",
        "interlagos": "Sao Paulo.avif",
        "jeddah": "Saudi.avif",
        "las-vegas": "Las Vegas.avif",
        "lusail": "Lusail.avif",
        "marina-bay": "Marina Bay.avif",
        "melbourne": "Melborne.avif",
        "mexico-city": "Mexico.avif",
        "miami": "miami.avif",
        "monaco": "monaco.webp",
        "montreal": "Montreal.avif",
        "monza": "Monza.avif",
        "shanghai": "Shanghai.avif",
        "silverstone": "Silverstone.avif",
        "spa-francorchamps": "Spa.avif",
        "spielberg": "Spielberg.avif",
        "suzuka": "Suzuka.avif",
        "yas-marina": "Yas Island.avif",
        "zandvoort": "Zandvoort.avif",
    }

    LOCATION_LAYOUTS: ClassVar[dict[str, str]] = {
        "adelaide": "adelaide",
        "aida": "aida",
        "okayama": "aida",
        "ain-diab": "ain-diab",
        "ain diab": "ain-diab",
        "aintree": "aintree",
        "anderstorp": "anderstorp",
        "austin": "austin",
        "sakhir": "bahrain",
        "baku": "baku",
        "brands hatch": "brands-hatch",
        "bremgarten": "bremgarten",
        "greater noida": "buddh",
        "buddh": "buddh",
        "buenos aires": "buenos-aires",
        "le mans": "bugatti",
        "bugatti": "bugatti",
        "las vegas": "las-vegas",
        "catalunya": "catalunya",
        "barcelona": "catalunya",
        "clermont-ferrand": "clermont-ferrand",
        "dallas": "dallas",
        "detroit": "detroit",
        "dijon": "dijon",
        "donington": "donington",
        "east london": "east-london",
        "estoril": "estoril",
        "fuji": "fuji",
        "hockenheim": "hockenheimring",
        "hungaroring": "hungaroring",
        "budapest": "hungaroring",
        "imola": "imola",
        "indianapolis": "indianapolis",
        "interlagos": "interlagos",
        "sao paulo": "interlagos",
        "istanbul": "istanbul",
        "jacarepagua": "jacarepagua",
        "rio de janeiro": "jacarepagua",
        "jarama": "jarama",
        "jeddah": "jeddah",
        "jerez": "jerez",
        "kyalami": "kyalami",
        "long beach": "long-beach",
        "lusail": "lusail",
        "madring": "madring",
        "magny-cours": "magny-cours",
        "marina bay": "marina-bay",
        "singapore": "marina-bay",
        "melbourne": "melbourne",
        "mexico city": "mexico-city",
        "miami": "miami",
        "monaco": "monaco",
        "monte carlo": "monaco",
        "monsanto": "monsanto",
        "montjuic": "montjuic",
        "montjuïc": "montjuic",
        "montreal": "montreal",
        "mont-tremblant": "mont-tremblant",
        "monza": "monza",
        "mosport": "mosport",
        "mugello": "mugello",
        "nivelles": "nivelles",
        "nürburgring": "nurburgring",
        "nurburgring": "nurburgring",
        "paul ricard": "paul-ricard",
        "le castellet": "paul-ricard",
        "pedralbes": "pedralbes",
        "pescara": "pescara",
        "phoenix": "phoenix",
        "portimao": "portimao",
        "porto": "porto",
        "reims": "reims",
        "riverside": "riverside",
        "rouen": "rouen",
        "sebring": "sebring",
        "sepang": "sepang",
        "kuala lumpur": "sepang",
        "shanghai": "shanghai",
        "silverstone": "silverstone",
        "sochi": "sochi",
        "spa-francorchamps": "spa-francorchamps",
        "spielberg": "spielberg",
        "suzuka": "suzuka",
        "valencia": "valencia",
        "watkins glen": "watkins-glen",
        "yas marina": "yas-marina",
        "yeongam": "yeongam",
        "zandvoort": "zandvoort",
        "zeltweg": "zeltweg",
        "zolder": "zolder",
    }

    SEASONS_BY_LAYOUT: ClassVar[dict[str, tuple[tuple[str, int], ...]]] = {
        "adelaide": (("1985-1995", 1),),
        "aida": (("1994-1995", 1),),
        "ain-diab": (("1958", 1),),
        "aintree": (("1955, 1957, 1959, 1961-1962", 1),),
        "anderstorp": (("1973-1978", 1),),
        "austin": (("2012-2019, 2021-2026", 1),),
        "avus": (("1959", 1),),
        "bahrain": (
            ("2004-2009, 2011-2025", 1),
            ("2010", 2),
            ("2020", 3),
        ),
        "baku": (("2016-2019, 2021-2026", 1),),
        "brands-hatch": (
            ("1964, 1966, 1968, 1970, 1972, 1974", 1),
            ("1976, 1978, 1980, 1982-1986", 2),
        ),
        "bremgarten": (("1950-1954", 1),),
        "buddh": (("2011-2013", 1),),
        "buenos-aires": (
            ("1953-1958, 1960", 1),
            ("1972-1973", 2),
            ("1974-1975, 1977-1981", 3),
            ("1995-1998", 4),
        ),
        "bugatti": (("1967", 1),),
        "caesars-palace": (("1981-1982", 1),),
        "catalunya": (
            ("1991-1994", 1),
            ("1995-2003", 2),
            ("2004-2006", 3),
            ("2007-2020", 4),
            ("2021-2022", 5),
            ("2023-2026", 6),
        ),
        "clermont-ferrand": (("1965, 1969-1970, 1972", 1),),
        "dallas": (("1984", 1),),
        "detroit": (
            ("1982", 1),
            ("1983-1988", 2),
        ),
        "dijon": (
            ("1974", 1),
            ("1977, 1979, 1981-1982, 1984", 2),
        ),
        "donington": (("1993", 1),),
        "east-london": (("1962-1963, 1965", 1),),
        "estoril": (
            ("1984-1993", 1),
            ("1994-1996", 2),
        ),
        "fuji": (
            ("1976-1977", 1),
            ("2007-2008", 2),
        ),
        "hockenheimring": (
            ("1970, 1977-1981", 1),
            ("1982-1984, 1986-1991", 2),
            ("1992-2001", 3),
            ("2002-2006, 2008, 2010, 2012, 2014, 2016, 2018-2019", 4),
        ),
        "hungaroring": (
            ("1986-1988", 1),
            ("1989-2002", 2),
            ("2003-2026", 3),
        ),
        "imola": (
            ("1980-1994", 1),
            ("1995-2006", 2),
            ("2020-2025", 3),
        ),
        "indianapolis": (
            ("1950-1960", 1),
            ("2000-2007", 2),
        ),
        "interlagos": (
            ("1973-1977, 1979-1980", 1),
            ("1990-2026", 2),
        ),
        "istanbul": (("2005-2011, 2020-2021", 1),),
        "jacarepagua": (("1978, 1981-1989", 1),),
        "jarama": (
            ("1968, 1970, 1972, 1974, 1976-1979", 1),
            ("1981", 2),
        ),
        "jeddah": (("2021-2025", 1),),
        "jerez": (
            ("1986-1990", 1),
            ("1994, 1997", 2),
        ),
        "kyalami": (
            ("1967-1980, 1982-1985", 1),
            ("1992-1993", 2),
        ),
        "las-vegas": (("2023-2026", 1),),
        "long-beach": (
            ("1976-1981", 1),
            ("1982", 2),
            ("1983", 3),
        ),
        "lusail": (("2021, 2023-2026", 1),),
        "madring": (("2026", 1),),
        "magny-cours": (
            ("1991", 1),
            ("1992-2002", 2),
            ("2003-2008", 3),
        ),
        "marina-bay": (
            ("2008-2012", 1),
            ("2013-2014", 2),
            ("2015-2019, 2022", 3),
            ("2023-2026", 4),
        ),
        "melbourne": (
            ("1996-2019", 1),
            ("2022-2026", 2),
        ),
        "mexico-city": (
            ("1963-1970", 1),
            ("1986-1992", 2),
            ("2015-2019, 2021-2026", 3),
        ),
        "miami": (("2022-2026", 1),),
        "monaco": (
            ("1950", 1),
            ("1955-1972", 2),
            ("1973-1975", 3),
            ("1976-1985", 4),
            ("1986-2002", 5),
            ("2003-2019, 2021-2026", 6),
        ),
        "monsanto": (("1959", 1),),
        "montjuic": (("1969, 1971, 1973, 1975", 1),),
        "montreal": (
            ("1978", 1),
            ("1979-1986", 2),
            ("1988-1993", 3),
            ("1994-1995", 4),
            ("1996-2001", 5),
            ("2002-2019, 2022-2026", 6),
        ),
        "mont-tremblant": (("1968, 1970", 1),),
        "monza": (
            ("1950-1954", 1),
            ("1955-1956, 1960-1961", 2),
            ("1957-1959, 1962-1971", 3),
            ("1972-1973", 4),
            ("1974-1975", 5),
            ("1976-1979, 1981-1999", 6),
            ("2000-2026", 7),
        ),
        "mosport": (("1967, 1969, 1971-1974, 1976-1977", 1),),
        "mugello": (("2020", 1),),
        "nivelles": (("1972, 1974", 1),),
        "nurburgring": (
            ("1951-1958, 1961-1969, 1971-1976", 1),
            ("1984-1985", 2),
            ("1995-2001", 3),
            ("2002-2007, 2009, 2011, 2013, 2020", 4),
        ),
        "paul-ricard": (
            ("1971, 1973, 1975-1976, 1978, 1980, 1982-1983, 1985", 1),
            ("1986-1990", 2),
            ("2018-2019, 2021-2022", 3),
        ),
        "pedralbes": (("1951, 1954", 1),),
        "pescara": (("1957", 1),),
        "phoenix": (
            ("1989-1990", 1),
            ("1991", 2),
        ),
        "portimao": (("2020-2021", 1),),
        "porto": (("1958, 1960", 1),),
        "reims": (
            ("1950-1951", 1),
            ("1953-1954, 1956, 1958-1961, 1963, 1966", 2),
        ),
        "riverside": (("1960", 1),),
        "rouen": (
            ("1952", 1),
            ("1957, 1962, 1964, 1968", 2),
        ),
        "sebring": (("1959", 1),),
        "sepang": (("1999-2017, 2026", 1),),
        "shanghai": (("2004-2019, 2024-2026", 1),),
        "silverstone": (
            ("1950-1954, 1956, 1958, 1960, 1963, 1965, 1967, 1969, 1971, 1973", 1),
            ("1975, 1977, 1979, 1981, 1983, 1985", 2),
            ("1987-1990", 3),
            ("1991-1993", 4),
            ("1994-1995", 5),
            ("1996", 6),
            ("1997-2009", 7),
            ("2010-2026", 8),
        ),
        "sochi": (("2014-2021", 1),),
        "spa-francorchamps": (
            ("1950-1956, 1958-1968, 1970", 1),
            ("1983, 1985-2002", 2),
            ("2004-2005", 3),
            ("2007-2026", 4),
        ),
        "spielberg": (
            ("1970-1976", 1),
            ("1977-1987", 2),
            ("1997-2003, 2014-2026", 3),
        ),
        "suzuka": (
            ("1987-2002", 1),
            ("2003-2006, 2009-2019, 2022-2026", 2),
        ),
        "valencia": (("2008-2012", 1),),
        "watkins-glen": (
            ("1961-1970", 1),
            ("1971-1974", 2),
            ("1975-1980", 3),
        ),
        "yas-marina": (
            ("2009-2020", 1),
            ("2021-2026", 2),
        ),
        "yeongam": (("2010-2013", 1),),
        "zandvoort": (
            ("1952-1953, 1955, 1958-1971", 1),
            ("1973-1978", 2),
            ("1979", 3),
            ("1980-1985", 4),
            ("2021-2026", 5),
        ),
        "zeltweg": (("1964", 1),),
        "zolder": (
            ("1973", 1),
            ("1975-1982, 1984", 2),
        ),
    }

    # Races that used a non-standard layout within a season where the circuit
    # otherwise used its standard layout. Matched by (slug, season, marker).
    EVENT_LAYOUT_OVERRIDES: ClassVar[tuple[tuple[str, int, str, int], ...]] = (
        ("bahrain", 2020, "sakhir", 3),
    )

    @classmethod
    def slug_for_location(cls, location: str) -> str | None:
        """Return the track layout slug for a race location, if known."""
        return cls.LOCATION_LAYOUTS.get(location.strip().casefold())

    @classmethod
    def detailed_asset_for_location(cls, location: str) -> Path | None:
        """Return the repository-relative detailed circuit asset, if available."""
        slug = cls.slug_for_location(location)
        filename = cls.DETAILED_ASSETS.get(slug) if slug is not None else None
        if filename is None:
            return None
        return Path("Tracks") / "detailed" / filename

    @classmethod
    def layout_generation(cls, slug: str, season: int) -> int | None:
        """Return the layout generation used at ``slug`` for ``season``."""
        for season_spec, generation in cls.SEASONS_BY_LAYOUT.get(slug, ()):
            for start, end in parse_season_ranges(season_spec):
                if start <= season <= end:
                    return generation
        return None

    @classmethod
    def layout_generation_for_race(
        cls,
        slug: str,
        season: int,
        event_name: str,
    ) -> int | None:
        """Resolve the layout for a specific race, honouring one-off layouts."""
        event = event_name.casefold()
        for circuit, override_season, marker, generation in cls.EVENT_LAYOUT_OVERRIDES:
            if circuit == slug and override_season == season and marker in event:
                return generation
        return cls.layout_generation(slug, season)
