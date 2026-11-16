import ast
import inspect
from pathlib import Path
from time import perf_counter

import numpy as np
import pytest

from f1_replay.track.catmull_rom import interpolate_catmull_rom


def call_student_algorithm(*args: object, **kwargs: object) -> np.ndarray:
    """Mark only the unimplemented stub as expected; test real code normally."""
    try:
        return interpolate_catmull_rom(*args, **kwargs)
    except NotImplementedError as error:
        pytest.xfail(str(error))


def square_control_points(*, duplicated_close: bool = True) -> list[list[float]]:
    points = [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]]
    if duplicated_close:
        points.append(points[0].copy())
    return points


def test_public_signature_is_stable() -> None:
    signature = inspect.signature(interpolate_catmull_rom)

    assert list(signature.parameters) == ["points", "num_samples", "closed"]
    assert signature.parameters["closed"].kind == inspect.Parameter.KEYWORD_ONLY


def test_algorithm_does_not_import_scipy() -> None:
    source_path = Path(inspect.getsourcefile(interpolate_catmull_rom))
    tree = ast.parse(source_path.read_text(encoding="utf-8"))
    imported_modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported_modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            imported_modules.add(node.module)

    assert not any(module.startswith("scipy") for module in imported_modules)


def test_closed_track_returns_requested_shape_and_dtype() -> None:
    result = call_student_algorithm(
        square_control_points(),
        num_samples=41,
        closed=True,
    )

    assert isinstance(result, np.ndarray)
    assert result.shape == (41, 2)
    assert result.dtype == np.float64
    assert np.isfinite(result).all()


def test_closed_track_is_exactly_closed() -> None:
    result = call_student_algorithm(
        square_control_points(),
        num_samples=41,
        closed=True,
    )

    assert np.array_equal(result[0], result[-1])


def test_closed_3_control_points() -> None:
    controls = [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0]]

    result = call_student_algorithm(
        controls,
        num_samples=41,
        closed=True,
    )

    assert result.shape == pytest.approx((41, 2))


def test_closed_curve_passes_through_each_control_point() -> None:
    controls = np.asarray(square_control_points(duplicated_close=False))

    result = call_student_algorithm(
        controls,
        num_samples=41,
        closed=True,
    )

    assert result[0] == pytest.approx(controls[0])
    assert result[10] == pytest.approx(controls[1])
    assert result[20] == pytest.approx(controls[2])
    assert result[30] == pytest.approx(controls[3])
    assert result[40] == pytest.approx(controls[0])


def test_open_curve_preserves_endpoints_and_known_midpoint() -> None:
    controls = [[0.0, 0.0], [10.0, 0.0], [20.0, 0.0], [30.0, 0.0]]

    result = call_student_algorithm(controls, num_samples=7, closed=False)

    assert result[0] == pytest.approx(controls[0])
    assert result[3] == pytest.approx([15.0, 0.0])
    assert result[-1] == pytest.approx(controls[-1])


def test_input_is_not_mutated() -> None:
    controls = square_control_points()
    original = [point.copy() for point in controls]

    call_student_algorithm(controls, num_samples=41, closed=True)

    assert controls == original


def test_result_is_deterministic() -> None:
    controls = square_control_points()

    first = call_student_algorithm(controls, num_samples=101, closed=True)
    second = call_student_algorithm(controls, num_samples=101, closed=True)

    assert np.array_equal(first, second)


def test_translation_and_scale_do_not_change_curve_shape() -> None:
    controls = np.asarray(square_control_points(), dtype=np.float64)
    transformed_controls = controls * 2.5 + np.asarray([7.0, -3.0])

    original = call_student_algorithm(controls, num_samples=81, closed=True)
    transformed = call_student_algorithm(
        transformed_controls,
        num_samples=81,
        closed=True,
    )

    assert transformed == pytest.approx(original * 2.5 + np.asarray([7.0, -3.0]))


@pytest.mark.parametrize(
    "invalid_points",
    [
        "not points",
        [[0.0]],
        [[0.0, 0.0, 1.0]],
        [[0.0, 0.0], [True, 1.0], [2.0, 2.0]],
        [[0.0, 0.0], ["1", 1.0], [2.0, 2.0]],
    ],
)
def test_rejects_malformed_coordinates(invalid_points: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        call_student_algorithm(invalid_points, num_samples=20, closed=True)


@pytest.mark.parametrize("invalid_value", [float("nan"), float("inf"), -float("inf")])
def test_rejects_non_finite_coordinates(invalid_value: float) -> None:
    points = [[0.0, 0.0], [10.0, 0.0], [10.0, invalid_value]]

    with pytest.raises(ValueError, match="finite"):
        call_student_algorithm(points, num_samples=20, closed=True)


@pytest.mark.parametrize("invalid_samples", [True, 20.0, "20", None])
def test_rejects_non_integer_sample_counts(invalid_samples: object) -> None:
    with pytest.raises(TypeError, match="num_samples"):
        call_student_algorithm(
            square_control_points(),
            num_samples=invalid_samples,
            closed=True,
        )


@pytest.mark.parametrize(
    ("closed", "num_samples"),
    [(True, 2), (False, 1), (True, 0), (False, -1)],
)
def test_rejects_insufficient_sample_counts(
    closed: bool,
    num_samples: int,
) -> None:
    with pytest.raises(ValueError, match="num_samples"):
        call_student_algorithm(
            square_control_points(),
            num_samples=num_samples,
            closed=closed,
        )


def test_rejects_insufficient_closed_control_points() -> None:
    with pytest.raises(ValueError, match="closed"):
        call_student_algorithm(
            [[0.0, 0.0], [10.0, 0.0]],
            num_samples=20,
            closed=True,
        )


def test_rejects_insufficient_open_control_points() -> None:
    with pytest.raises(ValueError, match="open"):
        call_student_algorithm(
            [[0.0, 0.0]],
            num_samples=20,
            closed=False,
        )


# Extra test to ensure performance and accuracy
def test_production_sized_interpolation_completes_within_two_seconds() -> None:
    angles = np.linspace(0.0, 2.0 * np.pi, 648, endpoint=False)
    controls = np.column_stack((5000.0 * np.cos(angles), 3000.0 * np.sin(angles)))
    controls = np.vstack((controls, controls[0]))

    started = perf_counter()
    result = call_student_algorithm(controls, num_samples=2000, closed=True)
    elapsed = perf_counter() - started

    assert result.shape == (2000, 2)
    assert np.isfinite(result).all()
    assert elapsed < 2.0
