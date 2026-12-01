"""Tests for blocks_runtime.py -- the Python side of generated block
programs. Ported from MataTurboPi's test_blocks_runtime.py, scoped to
SpiderPi's own core catalogue (no arm/vision-direction blocks yet).

Uses a fake robot object (no hardware, no student_robot_v2 import needed)
so these run on any dev machine. Run manually:

    python3 common/tests/test_blocks_runtime.py
"""
import io
import sys
import contextlib
from pathlib import Path

_LIB = Path(__file__).resolve().parents[1] / "lib"


def _load_blocks_runtime():
    if str(_LIB) not in sys.path:
        sys.path.insert(0, str(_LIB))
    sys.modules.pop("blocks_runtime", None)
    import importlib
    return importlib.import_module("blocks_runtime")


class _FakeRobot:
    """Minimal stand-in for the real myRobot object."""
    def __init__(self, distance_value=None, distance_raises=False, can_see_value=True, can_see_raises=False):
        self.stopped = False
        self.stop_calls = 0
        self._distance_value = distance_value
        self._distance_raises = distance_raises
        self._can_see_value = can_see_value
        self._can_see_raises = can_see_raises
        self.distance = self
        self.vision = self

    def stop(self):
        self.stopped = True
        self.stop_calls += 1

    # distance.cm()
    def cm(self):
        if self._distance_raises:
            raise RuntimeError("SpiderPi distance sensor unavailable: no I2C ack")
        return self._distance_value

    # vision.can_see(color=..., show=...)
    def can_see(self, color="red", show=False):
        if self._can_see_raises:
            raise RuntimeError("camera not ready")
        return self._can_see_value


def _capture_stdout(fn):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fn()
    return buf.getvalue()


def test_blk_prints_marker_with_the_given_id():
    br = _load_blocks_runtime()
    out = _capture_stdout(lambda: br.blk("abc123"))
    assert "\x1eBLK abc123" in out


def test_finish_stops_the_robot_and_prints_done_marker():
    br = _load_blocks_runtime()
    robot = _FakeRobot()
    out = _capture_stdout(lambda: br.finish(robot))
    assert robot.stopped is True
    assert "\x1eDONE" in out


def test_finish_with_no_robot_does_not_crash():
    br = _load_blocks_runtime()
    out = _capture_stdout(lambda: br.finish(None))
    assert "\x1eDONE" in out


def test_guard_stops_the_robot_even_when_the_body_raises():
    br = _load_blocks_runtime()
    robot = _FakeRobot()

    def body():
        with br.guard(robot):
            raise RuntimeError("boom")

    out = _capture_stdout(body)
    assert robot.stopped is True
    assert "\x1eERR " in out
    assert "\x1eDONE" in out


def test_guard_stops_the_robot_on_success_too():
    br = _load_blocks_runtime()
    robot = _FakeRobot()

    def body():
        with br.guard(robot):
            pass

    _capture_stdout(body)
    assert robot.stopped is True
    assert robot.stop_calls == 1


def test_distance_cm_or_returns_real_value():
    br = _load_blocks_runtime()
    robot = _FakeRobot(distance_value=42)
    assert br.distance_cm_or(robot) == 42


def test_distance_cm_or_returns_default_when_sensor_raises():
    br = _load_blocks_runtime()
    robot = _FakeRobot(distance_raises=True)
    assert br.distance_cm_or(robot) == 999


def test_distance_cm_or_returns_default_when_value_is_none():
    br = _load_blocks_runtime()
    robot = _FakeRobot(distance_value=None)
    assert br.distance_cm_or(robot) == 999


def test_distance_cm_or_custom_default():
    br = _load_blocks_runtime()
    robot = _FakeRobot(distance_raises=True)
    assert br.distance_cm_or(robot, default=12) == 12


def test_can_see_color_is_true_when_seen():
    br = _load_blocks_runtime()
    robot = _FakeRobot(can_see_value=True)
    assert br.can_see_color_is(robot, "red") is True


def test_can_see_color_is_false_when_not_seen():
    br = _load_blocks_runtime()
    robot = _FakeRobot(can_see_value=False)
    assert br.can_see_color_is(robot, "red") is False


def test_can_see_color_is_false_on_vision_failure():
    br = _load_blocks_runtime()
    robot = _FakeRobot(can_see_raises=True)
    assert br.can_see_color_is(robot, "red") is False


def test_friendly_message_maps_distance_sensor_failure():
    br = _load_blocks_runtime()
    msg = br._friendly_message(RuntimeError("SpiderPi distance sensor unavailable: no I2C ack"))
    assert "distance sensor" in msg.lower()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failures = 0
    for fn in fns:
        try:
            fn()
            print(f"ok      {fn.__name__}")
        except AssertionError as e:
            failures += 1
            print(f"FAIL    {fn.__name__}: {e}")
        except Exception as e:
            failures += 1
            print(f"ERROR   {fn.__name__}: {e}")
    print(f"{len(fns) - failures}/{len(fns)} passed")
    sys.exit(1 if failures else 0)
