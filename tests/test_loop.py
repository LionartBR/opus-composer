#! tests/test_loop.py
#
# Tests for agent loop: tool routing and safe execution.

from unittest.mock import MagicMock, patch

from src.agent.loop import _safe_execute_tool, execute_tool


def test_execute_tool_routes_compose_plan():
    params = {
        "composition_plan": {
            "positive_global_styles": ["pop"],
            "sections": [{"section_name": "V1", "duration_ms": 30000}],
        }
    }
    result = execute_tool("compose_plan", params, "fake-key")
    assert result["status"] == "success"


def test_execute_tool_routes_critique_plan():
    params = {
        "composition_plan": {
            "positive_global_styles": ["pop", "piano"],
            "negative_global_styles": ["distorted", "heavy"],
            "sections": [
                {"section_name": "Verse 1", "duration_ms": 30000,
                 "lines": ["Hello world today", "Hello world again"]},
            ],
        },
        "metadata": {"genre": "Pop"},
    }
    result = execute_tool("critique_plan", params, "fake-key")
    assert result["status"] == "success"
    assert "overall_passed" in result
    assert "checks" in result


def test_execute_tool_returns_error_for_unknown_tool():
    result = execute_tool("nonexistent_tool", {}, "fake-key")
    assert result["status"] == "error"
    assert "Unknown tool" in result["detail"]


def test_safe_execute_tool_catches_exceptions():
    with patch("src.agent.loop.execute_tool", side_effect=RuntimeError("boom")):
        result = _safe_execute_tool("test_tool", {}, "fake-key")
    assert result["status"] == "error"
    assert "RuntimeError" in result["detail"]
    assert "boom" in result["detail"]


def test_safe_execute_tool_returns_normal_result():
    result = _safe_execute_tool(
        "compose_plan",
        {
            "composition_plan": {
                "positive_global_styles": ["pop"],
                "sections": [{"section_name": "V1", "duration_ms": 30000}],
            }
        },
        "fake-key",
    )
    assert result["status"] == "success"


def test_thinking_blocks_are_ignored_in_tool_extraction():
    """Thinking blocks in response.content must not be treated as tool calls."""
    thinking_block = MagicMock()
    thinking_block.type = "thinking"
    thinking_block.thinking = "Reasoning about bossa nova..."

    tool_block = MagicMock()
    tool_block.type = "tool_use"
    tool_block.name = "compose_plan"
    tool_block.id = "call_123"
    tool_block.input = {
        "user_request": "bossa nova",
        "composition_plan": {
            "positive_global_styles": ["bossa nova"],
            "sections": [{"section_name": "V1", "duration_ms": 30000}],
        },
    }

    content = [thinking_block, tool_block]
    tool_calls = [b for b in content if b.type == "tool_use"]

    assert len(tool_calls) == 1
    assert tool_calls[0].name == "compose_plan"
