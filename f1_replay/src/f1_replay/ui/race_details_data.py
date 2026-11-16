"""Curated presentation metadata for the race-details screen."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from f1_replay.importers.race_catalog import RaceSummary
from f1_replay.ui.track_layouts import TrackLayouts


# 
# - race_details.py ("from f1_replay.ui.race_details_data import CircuitPresentation, RaceDetailsData")


@dataclass(frozen=True)
class CircuitPresentation:
    circuit_name: str
    length_km: float | None
    circuit_type: str
    first_grand_prix: int | None


class RaceDetailsData:
    """Resolve editable local presentation data without loading a FastF1 session."""

    CIRCUITS: ClassVar[dict[str, CircuitPresentation]] = {
        "austin": CircuitPresentation(
            "Circuit of the Americas", 5.513, "Permanent circuit", 2012
        ),
        "bahrain": CircuitPresentation(
            "Bahrain International Circuit", 5.412, "Permanent circuit", 2004
        ),
        "baku": CircuitPresentation("Baku City Circuit", 6.003, "Street circuit", 2016),
        "catalunya": CircuitPresentation(
            "Circuit de Barcelona-Catalunya", 4.657, "Permanent circuit", 1991
        ),
        "hungaroring": CircuitPresentation(
            "Hungaroring", 4.381, "Permanent circuit", 1986
        ),
        "imola": CircuitPresentation(
            "Autodromo Enzo e Dino Ferrari", 4.909, "Permanent circuit", 1980
        ),
        "interlagos": CircuitPresentation(
            "Autodromo Jose Carlos Pace", 4.309, "Permanent circuit", 1973
        ),
        "jeddah": CircuitPresentation(
            "Jeddah Corniche Circuit", 6.174, "Street circuit", 2021
        ),
        "las-vegas": CircuitPresentation(
            "Las Vegas Strip Circuit", 6.201, "Street circuit", 2023
        ),
        "lusail": CircuitPresentation(
            "Lusail International Circuit", 5.419, "Permanent circuit", 2021
        ),
        "marina-bay": CircuitPresentation(
            "Marina Bay Street Circuit", 4.940, "Street circuit", 2008
        ),
        "melbourne": CircuitPresentation(
            "Albert Park Grand Prix Circuit", 5.278, "Temporary circuit", 1996
        ),
        "mexico-city": CircuitPresentation(
            "Autodromo Hermanos Rodriguez", 4.304, "Permanent circuit", 1963
        ),
        "miami": CircuitPresentation(
            "Miami International Autodrome", 5.412, "Temporary circuit", 2022
        ),
        "monaco": CircuitPresentation(
            "Circuit de Monaco", 3.337, "Street circuit", 1950
        ),
        "montreal": CircuitPresentation(
            "Circuit Gilles-Villeneuve", 4.361, "Temporary circuit", 1978
        ),
        "monza": CircuitPresentation(
            "Autodromo Nazionale Monza", 5.793, "Permanent circuit", 1950
        ),
        "shanghai": CircuitPresentation(
            "Shanghai International Circuit", 5.451, "Permanent circuit", 2004
        ),
        "silverstone": CircuitPresentation(
            "Silverstone Circuit", 5.891, "Permanent circuit", 1950
        ),
        "spa-francorchamps": CircuitPresentation(
            "Circuit de Spa-Francorchamps", 7.004, "Permanent circuit", 1950
        ),
        "spielberg": CircuitPresentation(
            "Red Bull Ring", 4.318, "Permanent circuit", 1970
        ),
        "suzuka": CircuitPresentation(
            "Suzuka International Racing Course", 5.807, "Permanent circuit", 1987
        ),
        "yas-marina": CircuitPresentation(
            "Yas Marina Circuit", 5.281, "Permanent circuit", 2009
        ),
        "zandvoort": CircuitPresentation(
            "Circuit Zandvoort", 4.259, "Permanent circuit", 1952
        ),
    }

    PHOTO_INDEX_BY_SLUG: ClassVar[dict[str, int]] = {
        "monaco": 1,
        "spa-francorchamps": 2,
        "spielberg": 4,
        "melbourne": 5,
        "zandvoort": 10,
        "marina-bay": 12,
    }

    @classmethod
    def circuit_for(cls, race: RaceSummary) -> CircuitPresentation:
        slug = TrackLayouts.slug_for_location(race.location)
        if slug is not None and slug in cls.CIRCUITS:
            return cls.CIRCUITS[slug]
        return CircuitPresentation(
            circuit_name=f"{race.location} Circuit",
            length_km=None,
            circuit_type="Circuit information unavailable",
            first_grand_prix=None,
        )

    @classmethod
    def photo_index_for(cls, race: RaceSummary) -> int:
        slug = TrackLayouts.slug_for_location(race.location)
        if slug is not None and slug in cls.PHOTO_INDEX_BY_SLUG:
            return cls.PHOTO_INDEX_BY_SLUG[slug]
        return (race.round_number - 1) % 12 + 1
