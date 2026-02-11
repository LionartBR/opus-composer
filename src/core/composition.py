#! src/core/composition.py
#
# Pure composition logic: plan validation, plan extraction, and metadata persistence.
#
# ## Invariants
# - validate_and_return_plan is pure: no network IO, no side effects
# - extract_latest_plan is pure: reads conversation history, no side effects
# - Section durations must be 3000-120000ms (ElevenLabs hard limit)
# - Lyric lines must be <= 200 characters
# - All composition plan fields use snake_case
#
# ## Design Decisions
# - Validation returns dict with status key (not exceptions) to match
#   the tool result pattern used throughout the agent loop.
# - extract_latest_plan scans the full conversation history (not just the
#   last response) because compose_plan calls happen in intermediate agent
#   iterations, not in the final end_turn response.
# - save_lyrics_and_metadata writes companion files next to the song MP3
#   rather than a separate directory, keeping outputs self-contained.

import json
import os


def extract_latest_plan(conversation_history: list) -> tuple[dict | None, dict | None]:
    """Scan conversation history for the most recent compose_plan tool call.

    Returns (composition_plan, metadata) from the latest compose_plan
    tool use block, or (None, None) if not found.

    Scans in reverse so the most recent plan is returned first.
    Uses getattr for duck-typing compatibility with Anthropic SDK block objects.
    """
    for msg in reversed(conversation_history):
        if msg.get("role") != "assistant":
            continue
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        for block in reversed(content):
            if (
                getattr(block, "type", None) == "tool_use"
                and getattr(block, "name", None) == "compose_plan"
            ):
                input_data = getattr(block, "input", None)
                if not isinstance(input_data, dict):
                    continue
                plan = input_data.get("composition_plan")
                metadata = input_data.get("metadata", {})
                return plan, metadata
    return None, None


def validate_and_return_plan(params: dict) -> dict:
    """Validate the composition plan structure and return it.

    Returns a dict with status 'success' and the validated plan,
    or status 'error' with a detail message.
    """
    plan = params.get("composition_plan")
    if not plan:
        return {"status": "error", "detail": "Missing composition_plan in params"}

    sections = plan.get("sections", [])
    if not sections:
        return {"status": "error", "detail": "Plan has no sections"}

    for section in sections:
        duration = section.get("duration_ms", 0)
        if duration < 3000 or duration > 120000:
            return {
                "status": "error",
                "detail": (
                    f"Section '{section.get('section_name', '?')}' has invalid duration: "
                    f"{duration}ms (must be 3000-120000)"
                ),
            }

        for line in section.get("lines", []):
            if len(line) > 200:
                return {
                    "status": "error",
                    "detail": (
                        f"Lyric line exceeds 200 chars in section "
                        f"'{section.get('section_name', '?')}': '{line[:50]}...'"
                    ),
                }

    total_duration = sum(s.get("duration_ms", 0) for s in sections)

    return {
        "status": "success",
        "composition_plan": plan,
        "metadata": params.get("metadata", {}),
        "total_duration_ms": total_duration,
        "section_count": len(sections),
    }


def save_lyrics_and_metadata(plan: dict, metadata: dict, song_file: str) -> dict:
    """Save lyrics and metadata as companion files next to the song MP3.

    Creates two files:
    - {base}_lyrics.txt with formatted lyrics by section
    - {base}_metadata.json with full plan and metadata
    """
    base = os.path.splitext(song_file)[0]

    lyrics_path = f"{base}_lyrics.txt"
    with open(lyrics_path, "w", encoding="utf-8") as f:
        for section in plan.get("sections", []):
            lines = section.get("lines", [])
            if lines:
                f.write(f"[{section.get('section_name', 'Section')}]\n")
                for line in lines:
                    f.write(f"{line}\n")
                f.write("\n")

    metadata_path = f"{base}_metadata.json"
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(
            {"metadata": metadata, "composition_plan": plan},
            f,
            indent=2,
            ensure_ascii=False,
        )

    return {"lyrics_file": lyrics_path, "metadata_file": metadata_path}
