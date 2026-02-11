#! tests/test_composition.py
#
# Tests for pure composition logic: plan validation and metadata persistence.

import json
import os
import tempfile
from types import SimpleNamespace

from src.core.composition import (
    extract_latest_plan,
    save_lyrics_and_metadata,
    validate_and_return_plan,
)


def _make_plan(sections=None, positive_global_styles=None):
    """Helper: build a minimal valid composition plan params dict."""
    if sections is None:
        sections = [
            {
                "section_name": "Verse 1",
                "duration_ms": 30000,
                "lines": ["First line of the verse", "Second line of the verse"],
            }
        ]
    return {
        "user_request": "test song",
        "composition_plan": {
            "positive_global_styles": positive_global_styles or ["pop", "piano"],
            "sections": sections,
        },
        "metadata": {"genre": "Pop", "mood": "Happy"},
    }


# --- validate_and_return_plan ---


def test_valid_plan_returns_success():
    result = validate_and_return_plan(_make_plan())
    assert result["status"] == "success"
    assert result["section_count"] == 1
    assert result["total_duration_ms"] == 30000
    assert result["composition_plan"]["positive_global_styles"] == ["pop", "piano"]


def test_missing_composition_plan_returns_error():
    result = validate_and_return_plan({"user_request": "test"})
    assert result["status"] == "error"
    assert "Missing composition_plan" in result["detail"]


def test_empty_sections_returns_error():
    params = _make_plan(sections=[])
    result = validate_and_return_plan(params)
    assert result["status"] == "error"
    assert "no sections" in result["detail"]


def test_duration_too_short_returns_error():
    params = _make_plan(
        sections=[{"section_name": "Short", "duration_ms": 1000, "lines": []}]
    )
    result = validate_and_return_plan(params)
    assert result["status"] == "error"
    assert "invalid duration" in result["detail"]
    assert "Short" in result["detail"]


def test_duration_too_long_returns_error():
    params = _make_plan(
        sections=[{"section_name": "Long", "duration_ms": 200000, "lines": []}]
    )
    result = validate_and_return_plan(params)
    assert result["status"] == "error"
    assert "invalid duration" in result["detail"]


def test_lyric_line_exceeds_200_chars_returns_error():
    long_line = "A" * 201
    params = _make_plan(
        sections=[{"section_name": "Wordy", "duration_ms": 30000, "lines": [long_line]}]
    )
    result = validate_and_return_plan(params)
    assert result["status"] == "error"
    assert "exceeds 200 chars" in result["detail"]


def test_lyric_line_exactly_200_chars_passes():
    line_200 = "B" * 200
    params = _make_plan(
        sections=[{"section_name": "Ok", "duration_ms": 30000, "lines": [line_200]}]
    )
    result = validate_and_return_plan(params)
    assert result["status"] == "success"


def test_multiple_sections_sums_duration():
    params = _make_plan(
        sections=[
            {"section_name": "Intro", "duration_ms": 10000, "lines": []},
            {"section_name": "Verse", "duration_ms": 30000, "lines": ["Hello"]},
            {"section_name": "Outro", "duration_ms": 15000, "lines": []},
        ]
    )
    result = validate_and_return_plan(params)
    assert result["status"] == "success"
    assert result["total_duration_ms"] == 55000
    assert result["section_count"] == 3


def test_metadata_defaults_to_empty_dict():
    params = {
        "user_request": "test",
        "composition_plan": {
            "positive_global_styles": ["rock"],
            "sections": [{"section_name": "V1", "duration_ms": 20000}],
        },
    }
    result = validate_and_return_plan(params)
    assert result["status"] == "success"
    assert result["metadata"] == {}


# --- save_lyrics_and_metadata ---


def test_save_lyrics_writes_formatted_file():
    plan = {
        "sections": [
            {"section_name": "Verse 1", "lines": ["Line one", "Line two"]},
            {"section_name": "Chorus", "lines": ["Chorus line"]},
            {"section_name": "Outro", "lines": []},
        ]
    }
    with tempfile.TemporaryDirectory() as tmp:
        song_path = os.path.join(tmp, "song_123.mp3")
        result = save_lyrics_and_metadata(plan, {"genre": "Pop"}, song_path)

        lyrics_path = result["lyrics_file"]
        assert os.path.exists(lyrics_path)

        with open(lyrics_path, encoding="utf-8") as f:
            content = f.read()

        assert "[Verse 1]" in content
        assert "Line one" in content
        assert "Line two" in content
        assert "[Chorus]" in content
        assert "Chorus line" in content
        # Outro has no lines — should not appear as a section header
        assert "[Outro]" not in content


def test_save_metadata_writes_json():
    plan = {
        "sections": [{"section_name": "V1", "lines": ["Hello"]}],
        "positive_global_styles": ["pop"],
    }
    metadata = {"genre": "Pop", "mood": "Happy"}

    with tempfile.TemporaryDirectory() as tmp:
        song_path = os.path.join(tmp, "song_456.mp3")
        result = save_lyrics_and_metadata(plan, metadata, song_path)

        metadata_path = result["metadata_file"]
        assert os.path.exists(metadata_path)

        with open(metadata_path, encoding="utf-8") as f:
            data = json.load(f)

        assert data["metadata"]["genre"] == "Pop"
        assert data["composition_plan"]["positive_global_styles"] == ["pop"]


# --- extract_latest_plan ---


def _tool_use_block(name, input_data):
    """Helper: create a mock tool_use block matching Anthropic SDK shape."""
    return SimpleNamespace(type="tool_use", name=name, input=input_data)


def _text_block(text):
    """Helper: create a mock text block matching Anthropic SDK shape."""
    return SimpleNamespace(type="text", text=text)


def test_extract_latest_plan_finds_plan_in_history():
    block = _tool_use_block(
        "compose_plan",
        {
            "composition_plan": {"positive_global_styles": ["pop"], "sections": []},
            "metadata": {"genre": "Pop"},
        },
    )
    history = [
        {"role": "user", "content": "make a song"},
        {"role": "assistant", "content": [block]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "1", "content": "{}"}]},
        {"role": "assistant", "content": [_text_block("Here's the plan...")]},
    ]
    plan, metadata = extract_latest_plan(history)
    assert plan == {"positive_global_styles": ["pop"], "sections": []}
    assert metadata == {"genre": "Pop"}


def test_extract_latest_plan_returns_none_when_no_plan():
    history = [
        {"role": "user", "content": "hello"},
        {"role": "assistant", "content": [_text_block("Hi!")]},
    ]
    plan, metadata = extract_latest_plan(history)
    assert plan is None
    assert metadata is None


def test_extract_latest_plan_returns_most_recent():
    old_block = _tool_use_block(
        "compose_plan",
        {
            "composition_plan": {"positive_global_styles": ["rock"], "sections": []},
            "metadata": {"genre": "Rock"},
        },
    )
    new_block = _tool_use_block(
        "compose_plan",
        {
            "composition_plan": {"positive_global_styles": ["jazz"], "sections": []},
            "metadata": {"genre": "Jazz"},
        },
    )
    history = [
        {"role": "assistant", "content": [old_block]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "1", "content": "{}"}]},
        {"role": "assistant", "content": [new_block]},
    ]
    plan, metadata = extract_latest_plan(history)
    assert plan["positive_global_styles"] == ["jazz"]
    assert metadata["genre"] == "Jazz"


def test_extract_latest_plan_ignores_other_tool_uses():
    music_block = _tool_use_block("generate_music", {"mode": "prompt"})
    history = [
        {"role": "assistant", "content": [music_block]},
    ]
    plan, metadata = extract_latest_plan(history)
    assert plan is None
    assert metadata is None


def test_extract_latest_plan_defaults_metadata_to_empty_dict():
    block = _tool_use_block(
        "compose_plan",
        {"composition_plan": {"positive_global_styles": ["pop"], "sections": []}},
    )
    history = [{"role": "assistant", "content": [block]}]
    plan, metadata = extract_latest_plan(history)
    assert plan is not None
    assert metadata == {}


# --- validate_and_return_plan edge cases ---


def test_section_without_lines_key_passes():
    params = _make_plan(
        sections=[{"section_name": "Interlude", "duration_ms": 10000}]
    )
    result = validate_and_return_plan(params)
    assert result["status"] == "success"


def test_empty_composition_plan_dict_returns_error():
    result = validate_and_return_plan({"composition_plan": {}})
    assert result["status"] == "error"


def test_section_missing_duration_defaults_to_invalid():
    params = _make_plan(
        sections=[{"section_name": "NoDuration"}]
    )
    result = validate_and_return_plan(params)
    assert result["status"] == "error"
    assert "invalid duration" in result["detail"]


# --- extract_latest_plan edge cases ---


def test_extract_latest_plan_skips_non_dict_input():
    """Block with non-dict input should be skipped, not crash."""
    block = SimpleNamespace(type="tool_use", name="compose_plan", input="not-a-dict")
    history = [{"role": "assistant", "content": [block]}]
    plan, metadata = extract_latest_plan(history)
    assert plan is None
    assert metadata is None
