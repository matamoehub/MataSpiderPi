#!/usr/bin/env python3
"""blocks_runtime.py

Python-side support for programs generated from the Blockly block
catalogue (common/lib/blocks/). Same contract as MataTurboPi's
blocks_runtime.py (see that file's docstring for the full design) --
ported here with SpiderPi's own student_robot_v2 API underneath
(myRobot.body/.lights/.sound/.speech/.distance instead of TurboPi's
myRobot.move/.eyes/.voice/.sonar).

    from blocks_runtime import start, blk, guard
    myRobot = start()
    with guard(myRobot):
        blk("a1b2")
        myRobot.body.forward(seconds=1)

- start() creates the robot the same way lesson_header.py does (bootstrap
  the ROS domain, then the module-level `bot` singleton -- SpiderPi's
  student_robot_v2 has no bot() factory, just `bot = RobotV2()`).
- blk(id) prints a one-line marker so the Blocks page can highlight the
  running block.
- guard(robot) catches any exception, reports a plain-English message,
  and always calls robot.stop() on the way out.
"""
from __future__ import annotations

import os
import re
import sys
import time
import traceback
from contextlib import contextmanager
from typing import Optional

_MARKER = "\x1e"
_BLOCK_MARKER = f"{_MARKER}BLK "
_ERROR_MARKER = f"{_MARKER}ERR "
_READY_MARKER = f"{_MARKER}READY"
_DONE_MARKER = f"{_MARKER}DONE"

_EXIT_SETTLE_S = float(os.environ.get("BLOCKS_EXIT_SETTLE_S", "0.3"))

_last_block_id: Optional[str] = None


def _friendly_message(exc: Exception) -> str:
    text = str(exc)
    name = type(exc).__name__
    if "arm" in text.lower() and ("not" in text.lower() or "unavailable" in text.lower()):
        return "This robot has no arm attachment."
    if "distance sensor unavailable" in text.lower():
        return "I can't read the distance sensor right now."
    if name in ("ConnectionError", "TimeoutError") or "timed out" in text.lower():
        return "The robot lost connection to a sensor or servo. Try again."
    if "camera" in text.lower() or "vision" in text.lower():
        return "I can't see well enough right now. Check the camera and lighting."
    return f"Something went wrong: {text}"


def _resolve_ros_domain() -> str:
    """Mirrors MataTurboPi's blocks_runtime.py -- every real robot runs
    on a domain derived from its own name, not ROS's default (0)."""
    for key in ("ROS_DOMAIN_ID", "ROBOT_DOMAIN_ID", "ROBOT_NUMBER"):
        value = os.environ.get(key)
        if value and value.strip().isdigit():
            return str(int(value.strip()))
    for key in ("ROBOT_NAME", "ROBOT_ID", "HOSTNAME"):
        value = os.environ.get(key)
        if value:
            match = re.search(r"(\d+)$", value.strip())
            if match:
                return str(int(match.group(1)))
    return "0"


def start():
    """Create and return the shared robot object, printing a ready marker.

    SpiderPi's student_robot_v2 has no bot(**kwargs) factory -- `bot` is
    a ready-made module-level RobotV2() instance -- so this just does the
    same ROS-domain bootstrap every lesson_header.py does (via
    common/lib/bootstrap.py's setup_ros_env(), same function name/shape
    MataTurboPi's bootstrap.py exposes) and returns that singleton.
    """
    os.environ["ROS_DOMAIN_ID"] = _resolve_ros_domain()
    try:
        import bootstrap
        bootstrap.setup_ros_env(default_domain=os.environ["ROS_DOMAIN_ID"])
    except Exception as exc:
        print(f"[blocks_runtime] bootstrap.setup_ros_env failed: {exc}", file=sys.stderr)

    print(f"ROS_DOMAIN_ID={os.environ.get('ROS_DOMAIN_ID', '0')}", flush=True)

    import student_robot_v2 as srv2
    robot = srv2.bot

    for _mod_name in ("robot_moves", "buzzer_lib", "lights_lib"):
        _mod = sys.modules.get(_mod_name)
        _where = getattr(_mod, "__file__", "not loaded") if _mod is not None else "not loaded"
        print(f"module {_mod_name}: {_where}", flush=True)

    print(_READY_MARKER, flush=True)
    return robot


def blk(block_id: str) -> None:
    global _last_block_id
    _last_block_id = block_id
    print(f"{_BLOCK_MARKER}{block_id}", flush=True)


def finish(robot=None) -> None:
    if robot is not None:
        try:
            robot.stop()
        except Exception:
            pass
    if _EXIT_SETTLE_S > 0:
        time.sleep(_EXIT_SETTLE_S)
    print(_DONE_MARKER, flush=True)


@contextmanager
def guard(robot=None):
    try:
        yield
    except Exception as exc:
        _report_error(exc)
    finally:
        finish(robot)


def distance_cm_or(robot, default: float = 999) -> float:
    """sensor_distance_cm block helper. SpiderPi's distance.cm() RAISES
    (no sensor / read failure) rather than returning None the way
    TurboPi's sonar.distance_cm() does -- either way a block program
    needs a plain number to compare against, so both become the same
    large "nothing there" default."""
    try:
        value = robot.distance.cm()
    except Exception:
        return default
    return default if value is None else value


def can_see_color_is(robot, color: str) -> bool:
    """sensor_can_see_color block helper -- SpiderPi's vision namespace
    has no direction decision like TurboPi's target_position(); can_see()
    is the simplest available primitive (is this colour visible at all)."""
    try:
        return bool(robot.vision.can_see(color=color, show=False))
    except Exception:
        return False


def count_color_or(robot, color: str, default: int = 0) -> int:
    """sensor_count_color block helper -- how many blobs of *color* the
    camera currently sees, or *default* on any read failure."""
    try:
        return int(robot.vision.count_color(color=color, show=False))
    except Exception:
        return default


def move_towards_color(robot, color: str) -> None:
    """vision_move_towards_color block helper -- wraps
    Vision.move_towards_color() (which already needs a body reference to
    step sideways/forward) so a block program never crashes just because
    the colour isn't visible right now."""
    try:
        robot.vision.move_towards_color(color=color)
    except Exception:
        pass


def hand_sign_or(robot, default: str = "") -> str:
    """sensor_hand_sign block helper -- returns the first recognised
    rock/paper/scissors-style game move from vision.recognize_hands(),
    or *default* if nothing was found."""
    try:
        result = robot.vision.recognize_hands(show=False)
    except Exception:
        return default
    moves = result.get("game_moves") or []
    return str(moves[0]) if moves else default


def can_see_face_is(robot) -> bool:
    """sensor_can_see_face block helper -- True when the camera currently
    sees a face, False on any read failure."""
    try:
        return bool(robot.vision.detect_faces(show=False).get("found"))
    except Exception:
        return False


def rps_winner(player: str, robot_move: str) -> str:
    """value_rps_winner block helper (lesson13) -- decide a rock/paper/
    scissors round. "retry" when no hand sign was seen (player is falsy,
    e.g. the empty string sensor_hand_sign returns by default)."""
    if not player:
        return "retry"
    if player == robot_move:
        return "draw"
    wins = {("rock", "scissors"), ("paper", "rock"), ("scissors", "paper")}
    return "player" if (player, robot_move) in wins else "robot"


def _report_error(exc: Exception) -> None:
    message = _friendly_message(exc)
    block_id = _last_block_id or ""
    print(f"{_ERROR_MARKER}{block_id}|{message}", flush=True)
    traceback.print_exc(file=sys.stderr)


__all__ = [
    "start",
    "blk",
    "finish",
    "guard",
    "distance_cm_or",
    "can_see_color_is",
    "hand_sign_or",
    "count_color_or",
    "move_towards_color",
    "rps_winner",
    "can_see_face_is",
]
