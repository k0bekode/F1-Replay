import numpy as np
import pytest

from f1_replay.models import Circuit, GeneratedTrackSample, TrackControlPoint
from f1_replay.track.track_generator import (
    PreparedTrackInput,
    generate_track,
    prepare_track_inputs,
)


@pytest.fixture
def circuit() -> Circuit:
    return Circuit("test", "Test Circuit", "United Kingdom", 0, 100, 0, 100, 12)


def make_control_points() -> list[TrackControlPoint]:
    coordinates_and_widths = [
        (10, 10, 10),
        (30, 10, 12),
        (50, 15, 14),
        (70, 30, 16),
        (75, 55, 18),
        (55, 75, 16),
        (25, 70, 12),
        (10, 10, 10),
    ]
    return [
        TrackControlPoint(
            control_point_id=f"point-{index}",
            circuit_id="test",
            point_order=index,
            x_coordinate=x_coordinate,
            y_coordinate=y_coordinate,
            track_width=track_width,
        )
        for index, (x_coordinate, y_coordinate, track_width) in enumerate(
            coordinates_and_widths,
            start=1,
        )
    ]


def test_prepare_track_inputs_orders_records_and_builds_arrays(
    circuit: Circuit,
) -> None:
    points = list(reversed(make_control_points()))

    prepared = prepare_track_inputs(circuit, points)

    assert [point.point_order for point in prepared.control_points] == list(range(1, 9))
    assert prepared.centre_points.shape == (8, 2)
    assert prepared.track_widths == pytest.approx([10, 12, 14, 16, 18, 16, 12, 10])
    assert np.array_equal(prepared.centre_points[0], prepared.centre_points[-1])


def test_prepare_track_inputs_does_not_mutate_source_records(
    circuit: Circuit,
) -> None:
    points = list(reversed(make_control_points()))
    original_order = list(points)

    prepare_track_inputs(circuit, points)

    assert points == original_order


def test_prepared_arrays_are_read_only(circuit: Circuit) -> None:
    prepared = prepare_track_inputs(circuit, make_control_points())

    with pytest.raises(ValueError):
        prepared.centre_points[0, 0] = 99
    with pytest.raises(ValueError):
        prepared.track_widths[0] = 99


def test_prepare_track_inputs_rejects_duplicate_orders(circuit: Circuit) -> None:
    points = make_control_points()
    duplicate = points[1]
    points[1] = TrackControlPoint(
        duplicate.control_point_id,
        duplicate.circuit_id,
        points[0].point_order,
        duplicate.x_coordinate,
        duplicate.y_coordinate,
        duplicate.track_width,
    )

    with pytest.raises(ValueError, match="order values must be unique"):
        prepare_track_inputs(circuit, points)


def test_prepare_track_inputs_rejects_mismatched_circuit(circuit: Circuit) -> None:
    points = make_control_points()
    point = points[3]
    points[3] = TrackControlPoint(
        point.control_point_id,
        "different-circuit",
        point.point_order,
        point.x_coordinate,
        point.y_coordinate,
        point.track_width,
    )

    with pytest.raises(ValueError, match="supplied circuit"):
        prepare_track_inputs(circuit, points)


def test_prepare_track_inputs_reuses_track_validation(circuit: Circuit) -> None:
    points = make_control_points()
    invalid_point = points[4]
    points[4] = TrackControlPoint(
        invalid_point.control_point_id,
        invalid_point.circuit_id,
        invalid_point.point_order,
        invalid_point.x_coordinate,
        invalid_point.y_coordinate,
        0,
    )

    with pytest.raises(ValueError, match="track_width=0"):
        prepare_track_inputs(circuit, points)


def test_prepare_track_inputs_rejects_non_records(circuit: Circuit) -> None:
    with pytest.raises(TypeError, match="TrackControlPoint"):
        prepare_track_inputs(circuit, [(10, 10)])


def test_prepare_track_inputs_joins_endpoints_within_tolerance(
    circuit: Circuit,
) -> None:
    points = make_control_points()
    final = points[-1]
    points[-1] = TrackControlPoint(
        final.control_point_id,
        final.circuit_id,
        final.point_order,
        10.5,
        10.5,
        20,
    )

    prepared = prepare_track_inputs(circuit, points)

    assert np.array_equal(prepared.centre_points[0], prepared.centre_points[-1])
    assert prepared.track_widths[-1] == prepared.track_widths[0]
    samples = generate_track(prepared, num_samples=100)
    assert samples[0].centre_x == samples[-1].centre_x
    assert samples[0].centre_y == samples[-1].centre_y


def test_prepare_track_inputs_rejects_unclosed_circuit(
    circuit: Circuit,
) -> None:
    points = make_control_points()
    points[-1] = TrackControlPoint(
        points[-1].control_point_id,
        points[-1].circuit_id,
        points[-1].point_order,
        12.0,
        12.0,
        points[-1].track_width,
    )
    with pytest.raises(ValueError, match="closed_circuit"):
        prepare_track_inputs(circuit, points)


@pytest.mark.parametrize("invalid_width", [float("nan"), float("inf")])
def test_prepare_track_inputs_rejects_non_finite_widths(
    circuit: Circuit,
    invalid_width: float,
) -> None:
    points = make_control_points()
    point = points[3]
    points[3] = TrackControlPoint(
        point.control_point_id,
        point.circuit_id,
        point.point_order,
        point.x_coordinate,
        point.y_coordinate,
        invalid_width,
    )

    with pytest.raises(ValueError, match="track width must be finite"):
        prepare_track_inputs(circuit, points)


@pytest.mark.parametrize("invalid_order", [True, 1.5, "1"])
def test_prepare_track_inputs_rejects_invalid_point_orders(
    circuit: Circuit,
    invalid_order: object,
) -> None:
    points = make_control_points()
    point = points[0]
    points[0] = TrackControlPoint(
        point.control_point_id,
        point.circuit_id,
        invalid_order,
        point.x_coordinate,
        point.y_coordinate,
        point.track_width,
    )

    with pytest.raises(TypeError, match="point_order"):
        prepare_track_inputs(circuit, points)


def test_generate_track_creates_smooth_closed_loop(circuit: Circuit) -> None:
    points = make_control_points()
    prepared = prepare_track_inputs(circuit, points)

    num_samples = 150
    samples = generate_track(prepared, num_samples=num_samples)

    assert len(samples) == num_samples
    assert all(isinstance(s, GeneratedTrackSample) for s in samples)

    # Check that sample ids and orders are set correctly
    for idx, s in enumerate(samples):
        assert s.generated_sample_id == f"test_{idx}"
        assert s.circuit_id == "test"
        assert s.sample_order == idx

    # Endpoints must be exactly matching to form a closed loop
    first, last = samples[0], samples[-1]
    assert first.centre_x == last.centre_x
    assert first.centre_y == last.centre_y
    assert first.inner_x == last.inner_x
    assert first.inner_y == last.inner_y
    assert first.outer_x == last.outer_x
    assert first.outer_y == last.outer_y
    assert first.tangent_x == last.tangent_x
    assert first.tangent_y == last.tangent_y
    assert first.normal_x == last.normal_x
    assert first.normal_y == last.normal_y


def test_generate_track_calculates_downstream_data(circuit: Circuit) -> None:
    points = make_control_points()
    prepared = prepare_track_inputs(circuit, points)

    samples = generate_track(prepared, num_samples=100)

    # Start cumulative distance should be 0.0, and increasing
    assert samples[0].cumulative_distance == 0.0
    for i in range(1, len(samples)):
        assert samples[i].cumulative_distance > samples[i - 1].cumulative_distance

    # Each boundary pair must be symmetrical around its centre point.
    for s in samples:
        centre = np.array([s.centre_x, s.centre_y])
        inner = np.array([s.inner_x, s.inner_y])
        outer = np.array([s.outer_x, s.outer_y])
        tangent = np.array([s.tangent_x, s.tangent_y])
        normal = np.array([s.normal_x, s.normal_y])

        assert (inner + outer) / 2 == pytest.approx(centre)
        assert np.linalg.norm(inner - centre) == pytest.approx(
            np.linalg.norm(outer - centre)
        )
        assert np.linalg.norm(outer - inner) > 0
        assert np.dot(tangent, normal) == pytest.approx(0.0, abs=1e-7)
        assert np.linalg.norm(tangent) == pytest.approx(1.0)
        assert np.linalg.norm(normal) == pytest.approx(1.0)


def test_generate_track_rejects_insufficient_samples(circuit: Circuit) -> None:
    points = make_control_points()
    prepared = prepare_track_inputs(circuit, points)

    with pytest.raises(ValueError, match="must be at least 3"):
        generate_track(prepared, num_samples=2)


@pytest.mark.parametrize("invalid_samples", [True, 100.0, "100", None])
def test_generate_track_rejects_non_integer_sample_counts(
    circuit: Circuit,
    invalid_samples: object,
) -> None:
    prepared = prepare_track_inputs(circuit, make_control_points())

    with pytest.raises(TypeError, match="num_samples"):
        generate_track(prepared, num_samples=invalid_samples)


def test_generate_track_rejects_wrong_prepared_type() -> None:
    with pytest.raises(TypeError, match="PreparedTrackInput"):
        generate_track(object())


def test_track_width_changes_do_not_move_centre_line(circuit: Circuit) -> None:
    constant_width_points = make_control_points()
    varied_width_points = [
        TrackControlPoint(
            point.control_point_id,
            point.circuit_id,
            point.point_order,
            point.x_coordinate,
            point.y_coordinate,
            5 if index % 2 == 0 else 50,
        )
        for index, point in enumerate(make_control_points())
    ]
    varied_width_points[-1] = TrackControlPoint(
        varied_width_points[-1].control_point_id,
        varied_width_points[-1].circuit_id,
        varied_width_points[-1].point_order,
        varied_width_points[-1].x_coordinate,
        varied_width_points[-1].y_coordinate,
        varied_width_points[0].track_width,
    )

    constant_samples = generate_track(
        prepare_track_inputs(circuit, constant_width_points),
        num_samples=100,
    )
    varied_samples = generate_track(
        prepare_track_inputs(circuit, varied_width_points),
        num_samples=100,
    )

    # pytest 9's approx does not compare nested tuples, so compare arrays.
    assert np.array(
        [(sample.centre_x, sample.centre_y) for sample in varied_samples]
    ) == pytest.approx(
        np.array([(sample.centre_x, sample.centre_y) for sample in constant_samples])
    )


def test_generate_track_preserves_full_width_on_straight_track() -> None:
    centre_points = np.asarray(
        [(float(x), 0.0) for x in range(0, 80, 10)],
        dtype=np.float64,
    )
    track_widths = np.full(len(centre_points), 10.0, dtype=np.float64)
    centre_points.flags.writeable = False
    track_widths.flags.writeable = False
    straight_circuit = Circuit(
        "straight",
        "Straight Test Track",
        "United Kingdom",
        0,
        70,
        -10,
        10,
        10,
    )
    prepared = PreparedTrackInput(
        circuit=straight_circuit,
        control_points=(),
        centre_points=centre_points,
        track_widths=track_widths,
    )

    samples = generate_track(prepared, num_samples=20)

    for sample in samples:
        centre = np.array([sample.centre_x, sample.centre_y])
        inner = np.array([sample.inner_x, sample.inner_y])
        outer = np.array([sample.outer_x, sample.outer_y])
        assert np.linalg.norm(inner - centre) == pytest.approx(5.0)
        assert np.linalg.norm(outer - centre) == pytest.approx(5.0)
        assert np.linalg.norm(outer - inner) == pytest.approx(10.0)


def test_generate_track_production_stress_test(circuit: Circuit) -> None:
    """Stress-test numerical stability, extreme bounds, and curvature."""
    # 1. Test extreme coordinate scale stability (precision check)
    scale = 1e6
    coords = [
        (10.0 * scale, 10.0 * scale, 10.0),
        (30.0 * scale, 10.0 * scale, 12.0),
        (50.0 * scale, 15.0 * scale, 14.0),
        (70.0 * scale, 30.0 * scale, 16.0),
        (75.0 * scale, 55.0 * scale, 18.0),
        (55.0 * scale, 75.0 * scale, 16.0),
        (25.0 * scale, 70.0 * scale, 12.0),
        (10.0 * scale, 10.0 * scale, 10.0),
    ]
    points = [
        TrackControlPoint(f"pt-{i}", "test", i, x, y, w)
        for i, (x, y, w) in enumerate(coords, start=1)
    ]
    prepared = prepare_track_inputs(
        circuit=Circuit("test", "Scaled", "UK", 0, 1e9, 0, 1e9, 12),
        control_points=points,
    )
    samples = generate_track(prepared, num_samples=200)
    assert len(samples) == 200
    assert np.isfinite([s.centre_x for s in samples]).all()
    assert np.isfinite([s.tangent_x for s in samples]).all()

    # 2. Test tight 180-degree hairpin turn (coordinate reversal / high curvature)
    # The interpolation and tangent/normal calculation must not collapse or produce NaNs.
    hairpin_coords = [
        (0.0, 0.0, 10.0),
        (10.0, 0.0, 10.0),
        (10.0, 0.001, 10.0),  # Very tight hairpin apex
        (0.0, 0.002, 10.0),
        (-5.0, -5.0, 10.0),
        (-10.0, -10.0, 10.0),
        (-5.0, -10.0, 10.0),
        (0.0, 0.0, 10.0),
    ]
    hairpin_points = [
        TrackControlPoint(f"hp-{i}", "test", i, x, y, w)
        for i, (x, y, w) in enumerate(hairpin_coords, start=1)
    ]
    prepared_hp = prepare_track_inputs(
        circuit=Circuit("test", "Hairpin", "Monaco", -20, 20, -20, 20, 10),
        control_points=hairpin_points,
    )
    samples_hp = generate_track(prepared_hp, num_samples=100)
    for s in samples_hp:
        assert np.isfinite(s.tangent_x) and np.isfinite(s.tangent_y)
        assert np.isfinite(s.normal_x) and np.isfinite(s.normal_y)
        # Verify unit magnitude of normals and tangents
        assert np.linalg.norm([s.tangent_x, s.tangent_y]) == pytest.approx(1.0)
        assert np.linalg.norm([s.normal_x, s.normal_y]) == pytest.approx(1.0)

    # 3. Test closed-loop boundary continuity (C1 alignment check)
    first = samples_hp[0]
    last = samples_hp[-1]
    # Center points must match exactly
    assert first.centre_x == last.centre_x
    assert first.centre_y == last.centre_y
    # Tangents, normals and boundaries must match to high tolerance
    assert first.tangent_x == pytest.approx(last.tangent_x, abs=1e-7)
    assert first.tangent_y == pytest.approx(last.tangent_y, abs=1e-7)
    assert first.normal_x == pytest.approx(last.normal_x, abs=1e-7)
    assert first.normal_y == pytest.approx(last.normal_y, abs=1e-7)
    assert first.inner_x == pytest.approx(last.inner_x, abs=1e-7)
    assert first.inner_y == pytest.approx(last.inner_y, abs=1e-7)
