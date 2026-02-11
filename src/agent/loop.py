#! src/agent/loop.py
#
# Agent loop: runs Claude Opus 4.6 with tools, executing tool calls
# until the model returns a final text response.
#
# ## Invariants
# - Max 15 iterations to prevent infinite loops
# - Tool calls within the same turn execute in parallel via ThreadPoolExecutor
# - _safe_execute_tool never lets exceptions crash the agent loop
#
# ## Design Decisions
# - compose_plan is a "structured output via tool use" pattern: Claude generates
#   the plan as tool input, the handler validates and returns it.
# - critique_plan routes to evaluate_plan (pure core logic) which runs
#   programmatic rubric checks and returns objective findings.
# - Tool results are always JSON strings to maintain a uniform interface.
# - Extended thinking (adaptive mode) is enabled so the model reasons about
#   music theory, harmonic progressions, and emotional arc before generating
#   composition plans. Adaptive mode is used instead of enabled mode because
#   the SDK recommends it for claude-opus-4-6 (enabled triggers a deprecation
#   warning). In adaptive mode the model decides how much to think per request.

import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor

import anthropic
from anthropic.types import Message

from src.agent.system_prompt import SYSTEM_PROMPT
from src.agent.tools import TOOLS
from src.core.composition import validate_and_return_plan
from src.core.critique import evaluate_plan
from src.shell.elevenlabs import generate_music, generate_sfx, narrate
from src.shell.ffmpeg import merge_audio

logger = logging.getLogger(__name__)

MAX_AGENT_ITERATIONS = 15


def run_agent(
    user_message: str,
    conversation_history: list | None = None,
    client: anthropic.Anthropic | None = None,
) -> tuple[Message, list]:
    """Run the Opus Composer agent loop.

    Takes a user message, sends it to Claude with tools, executes any
    tool calls, and loops until the model returns a final text response
    or the iteration limit is reached.

    Returns (response, conversation_history).
    """
    if client is None:
        client = anthropic.Anthropic()

    if conversation_history is None:
        conversation_history = []

    conversation_history.append({"role": "user", "content": user_message})

    elevenlabs_key = os.environ.get("ELEVENLABS_API_KEY", "")
    iterations = 0

    while iterations < MAX_AGENT_ITERATIONS:
        iterations += 1

        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=16384,
            thinking={"type": "adaptive"},
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=conversation_history,
        )

        conversation_history.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            return response, conversation_history

        # Execute tool calls in parallel
        tool_calls = [b for b in response.content if b.type == "tool_use"]
        if not tool_calls:
            return response, conversation_history

        with ThreadPoolExecutor(max_workers=len(tool_calls)) as executor:
            futures = {
                executor.submit(
                    _safe_execute_tool, b.name, b.input, elevenlabs_key
                ): b
                for b in tool_calls
            }

            tool_results = []
            for future, block in futures.items():
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(future.result()),
                    }
                )

        conversation_history.append({"role": "user", "content": tool_results})

    logger.warning(f"Agent hit iteration limit ({MAX_AGENT_ITERATIONS})")
    return response, conversation_history


def _safe_execute_tool(name: str, params: dict, elevenlabs_key: str) -> dict:
    """Execute a tool with error handling -- never lets exceptions crash the agent."""
    try:
        return execute_tool(name, params, elevenlabs_key)
    except Exception as e:
        logger.exception(f"Tool '{name}' failed with unexpected error")
        return {
            "status": "error",
            "detail": f"Tool execution failed: {type(e).__name__}: {str(e)}",
        }


def execute_tool(name: str, params: dict, elevenlabs_key: str) -> dict:
    """Tool execution router."""
    if name == "compose_plan":
        return validate_and_return_plan(params)
    elif name == "critique_plan":
        return evaluate_plan(params)
    elif name == "generate_music":
        return generate_music(params, elevenlabs_key)
    elif name == "generate_sfx":
        return generate_sfx(params, elevenlabs_key)
    elif name == "narrate":
        return narrate(params, elevenlabs_key)
    elif name == "merge_audio":
        return merge_audio(params)
    else:
        return {"status": "error", "detail": f"Unknown tool: {name}"}
