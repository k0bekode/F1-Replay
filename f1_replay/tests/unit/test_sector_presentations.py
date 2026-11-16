from f1_replay.models.sector_timing import SectorPerformance, SectorProgressFrame
from f1_replay.ui.components.driver_view.primitives import MUTED
from f1_replay.ui.components.driver_view.sector_times_card import SectorTimesCard
from f1_replay.ui.components.race_replay.sector_progress_pills import (
    COLOURS,
    SectorProgressPills,
)


def test_completed_driver_view_sector_keeps_its_result_colour() -> None:
    sector = SectorProgressFrame(
        1,
        1.0,
        21.5,
        21.5,
        -0.2,
        SectorPerformance.PERSONAL_BEST,
        active=False,
        completed=True,
    )
    colour = SectorTimesCard._colour(sector.performance)

    assert SectorTimesCard.label_colour(sector, None, colour) == colour
    assert colour != MUTED


def test_unstarted_new_lap_sector_returns_to_grey() -> None:
    sector = SectorProgressFrame(1)
    colour = SectorTimesCard._colour(sector.performance)

    assert SectorTimesCard.label_colour(sector, None, colour) == MUTED


def test_pulse_modulates_only_within_the_finished_classification_colour() -> None:
    purple = COLOURS[SectorPerformance.SESSION_BEST]

    dim = SectorProgressPills.pulse_colour(purple, 0.0)
    bright = SectorProgressPills.pulse_colour(purple, 1.0)

    assert bright == purple
    assert all(dim_channel <= base for dim_channel, base in zip(dim, purple))
    assert dim[2] > dim[0] > dim[1]
