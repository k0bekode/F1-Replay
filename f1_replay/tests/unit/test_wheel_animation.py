from dataclasses import replace
from pathlib import Path
import numpy as np
import pytest
from f1_replay.models.driver_view import DriverIdentity, DriverViewFrame, DriverTelemetry
from f1_replay.ui.components.driver_view.wheel_animation import WheelMotion, wheel_attributes, wheel_material


def frame(t=0, speed=36, playing=True, playback=1):
    return DriverViewFrame(identity=DriverIdentity('LEC', 'Leclerc', 'Ferrari'),
        telemetry=DriverTelemetry(speed_kmh=speed), elapsed_seconds=t,
        playing=playing, playback_speed=playback)


def test_speed_controls_distance_and_replay_rate_is_not_applied_twice():
    motion = WheelMotion()
    motion.update(frame())
    assert motion.update(frame(.1)) == pytest.approx(1)
    assert motion.update(frame(.3, playback=2)) == pytest.approx(3)
    assert motion.update(frame(.4, speed=72)) == pytest.approx(4.5)


def test_pause_stop_and_missing_telemetry_freeze_wheels():
    motion = WheelMotion()
    motion.update(frame())
    motion.update(frame(.1))
    for f in (frame(.1, playing=False), frame(.2, playing=False),
              frame(.2), frame(.3, speed=0), frame(.4, speed=None), frame(.5, speed=float('nan'))):
        assert motion.update(f) == pytest.approx(1)


def test_seek_and_driver_switch_reset_without_large_spin():
    motion = WheelMotion()
    motion.update(frame())
    motion.update(frame(.1))
    assert motion.update(frame(20)) == 0
    motion.update(frame(20.1))
    assert motion.update(frame(0)) == 0
    motion.update(frame(.1))
    assert motion.update(replace(frame(.2), identity=DriverIdentity('HAM', 'Hamilton', 'Ferrari'))) == 0


def test_repeated_render_of_same_frame_does_not_advance():
    motion = WheelMotion()
    motion.update(frame())
    motion.update(frame(.1))
    assert motion.update(frame(.1)) == pytest.approx(1)


def test_body_and_steering_wheel_never_receive_rotation_attributes():
    vertices = np.array([[1., .3, 2.], [-1., .3, 2.]])
    rig = [(np.array([1., .3, 2.]), .35), (np.array([-1., .3, 2.]), .35)]
    for name in ('paint', 'carbon', 'audi_steeringwheel.003', 'suspension'):
        assert not wheel_material(name)
        assert not wheel_attributes(vertices, name, rig, np.zeros(3), 5).any()
    attributes = wheel_attributes(vertices, 'sidewall.007', rig, np.zeros(3), 5)
    np.testing.assert_allclose(attributes[:, :3], vertices / 5)
    np.testing.assert_allclose(attributes[:, 3], .35)
