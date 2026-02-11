#! tests/test_tools.py
#
# Tests for tool schema structure — ensures all 6 tools are defined
# with correct names and required fields.

from src.agent.tools import TOOLS


def test_all_six_tools_defined():
    assert len(TOOLS) == 6


def test_tool_names():
    names = [t["name"] for t in TOOLS]
    assert names == [
        "compose_plan",
        "critique_plan",
        "generate_music",
        "generate_sfx",
        "narrate",
        "merge_audio",
    ]


def test_each_tool_has_description_and_schema():
    for tool in TOOLS:
        assert "description" in tool, f"{tool['name']} missing description"
        assert "input_schema" in tool, f"{tool['name']} missing input_schema"
        assert tool["input_schema"]["type"] == "object"


def test_compose_plan_requires_user_request_and_plan():
    compose = next(t for t in TOOLS if t["name"] == "compose_plan")
    required = compose["input_schema"]["required"]
    assert "user_request" in required
    assert "composition_plan" in required


def test_critique_plan_requires_composition_plan():
    critique = next(t for t in TOOLS if t["name"] == "critique_plan")
    assert "composition_plan" in critique["input_schema"]["required"]


def test_generate_music_requires_mode():
    gen = next(t for t in TOOLS if t["name"] == "generate_music")
    assert "mode" in gen["input_schema"]["required"]


def test_generate_sfx_requires_description():
    sfx = next(t for t in TOOLS if t["name"] == "generate_sfx")
    assert "description" in sfx["input_schema"]["required"]


def test_narrate_requires_text():
    narr = next(t for t in TOOLS if t["name"] == "narrate")
    assert "text" in narr["input_schema"]["required"]


def test_merge_audio_requires_operations():
    merge = next(t for t in TOOLS if t["name"] == "merge_audio")
    assert "operations" in merge["input_schema"]["required"]


def test_compose_plan_sections_use_snake_case():
    """Verify the schema uses snake_case field names (ElevenLabs requirement)."""
    compose = next(t for t in TOOLS if t["name"] == "compose_plan")
    plan_props = compose["input_schema"]["properties"]["composition_plan"]["properties"]

    assert "positive_global_styles" in plan_props
    assert "negative_global_styles" in plan_props

    section_props = plan_props["sections"]["items"]["properties"]
    assert "section_name" in section_props
    assert "positive_local_styles" in section_props
    assert "negative_local_styles" in section_props
    assert "duration_ms" in section_props
