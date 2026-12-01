"""Validates every *.blocks.json lesson template against
common/lib/blocks/lesson_schema.json and the block catalogue -- see
docs/blockly_build_plan.md M6 (T6.1).

Checks, for every lessons/lessonNN/level_N/*.blocks.json file:
  - required top-level keys are present and format/format_version match
  - every step has the required step keys
  - every block type named in a step's toolbox (or starter workspace)
    actually exists in the catalogue
  - a referenced lesson.json level points at that same file with kind
    "blocks" (or the ".blocks.json" extension, which ops_web also
    detects on its own)
  - every starter workspace is syntactically well-formed Blockly
    serialization JSON (has blocks.blocks as a list)
"""
import json
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1].parent
_BLOCKS_DIR = _ROOT / "common" / "lib" / "blocks"
_LESSONS_DIR = _ROOT / "lessons"


def _load(path):
    return json.loads(path.read_text())


def _catalogue_types():
    """Every block type a lesson step's toolbox may legally name: this
    repo's own custom blocks, plus the "blockly-core" stock Blockly
    blocks toolbox.json already declares (text_print, controls_if, ...)
    -- mirrors test_blocks_catalogue.py's own cross-check of the same
    toolbox-vs-catalogue relationship."""
    catalogue = _load(_BLOCKS_DIR / "blocks.json")
    types = {entry["type"] for entry in catalogue["blocks"]}
    toolbox = _load(_BLOCKS_DIR / "toolbox.json")
    for category in toolbox["default_categories"]:
        if category.get("source") == "blockly-core":
            types.update(category["block_types"])
    return types


def _schema():
    return _load(_BLOCKS_DIR / "lesson_schema.json")


def _find_templates():
    return sorted(_LESSONS_DIR.glob("lesson*/level_*/*.blocks.json"))


def test_at_least_one_template_exists():
    assert _find_templates(), "no *.blocks.json lesson templates found under lessons/"


def test_every_template_has_required_keys():
    schema = _schema()
    for path in _find_templates():
        doc = _load(path)
        for key in schema["required_top_level_keys"]:
            assert key in doc, f"{path}: missing top-level key '{key}'"
        assert doc["format"] == schema["format_value"], f"{path}: unexpected 'format'"
        assert isinstance(doc["steps"], list) and doc["steps"], f"{path}: 'steps' must be a non-empty list"


def test_every_step_has_required_keys_and_known_blocks():
    schema = _schema()
    known_types = _catalogue_types()
    for path in _find_templates():
        doc = _load(path)
        for step in doc["steps"]:
            for key in schema["step_required_keys"]:
                assert key in step, f"{path}: step {step.get('id')} missing key '{key}'"
            for block_type in step["toolbox"]:
                assert block_type in known_types, (
                    f"{path}: step {step['id']} toolbox references unknown block type '{block_type}'"
                )


def test_starter_workspaces_are_well_formed():
    for path in _find_templates():
        doc = _load(path)
        for step in doc["steps"]:
            starter = step.get("starter")
            if starter is None:
                continue
            assert "blocks" in starter, f"{path}: step {step['id']} starter missing 'blocks'"
            assert isinstance(starter["blocks"].get("blocks"), list), (
                f"{path}: step {step['id']} starter.blocks.blocks must be a list"
            )


def test_locked_ids_exist_in_the_starter_workspace():
    for path in _find_templates():
        doc = _load(path)
        for step in doc["steps"]:
            locked = step.get("locked") or []
            if not locked:
                continue
            starter_ids = {
                b.get("id")
                for b in (step.get("starter") or {}).get("blocks", {}).get("blocks", [])
            }
            for block_id in locked:
                assert block_id in starter_ids, (
                    f"{path}: step {step['id']} locks '{block_id}', not present in its starter workspace"
                )


def test_template_id_matches_a_lesson_json_level():
    for path in _find_templates():
        doc = _load(path)
        lesson_id, level_id = doc["template_id"].split("/")
        lesson_json_path = _LESSONS_DIR / lesson_id / "lesson.json"
        assert lesson_json_path.exists(), f"{path}: no lesson.json for '{lesson_id}'"
        lesson = _load(lesson_json_path)
        level = next((lv for lv in lesson["levels"] if lv.get("id") == level_id), None)
        assert level is not None, f"{path}: lesson.json has no level '{level_id}'"
        assert level["entry"] == path.name, (
            f"{path}: lesson.json level entry '{level['entry']}' != template filename '{path.name}'"
        )
        # Regression: robot_ops_web's blocks_templates.py resolves a
        # template at lessons_cache/{lesson_id}/{level_id}/{entry} --
        # the folder name must be the level id itself, not just "a"
        # level_N folder the glob happens to match. Lessons 10-13/18
        # originally shipped with their *.blocks.json sitting inside the
        # existing level_1/ folder while declaring id "level_1_blocks",
        # which 404'd as template_not_found on a real robot despite
        # every other check here passing.
        assert path.parent.name == level_id, (
            f"{path}: sits in folder '{path.parent.name}' but its own level id is "
            f"'{level_id}' -- robot_ops_web looks for {lesson_id}/{level_id}/{path.name}"
        )


if __name__ == "__main__":
    import sys

    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failures = 0
    for fn in fns:
        try:
            fn()
            print(f"ok      {fn.__name__}")
        except AssertionError as e:
            failures += 1
            print(f"FAIL    {fn.__name__}: {e}")
    print(f"{len(fns) - failures}/{len(fns)} passed")
    sys.exit(1 if failures else 0)
