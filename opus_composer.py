#! opus_composer.py
#
# CLI entry point for Opus Composer.
# Interactive loop: prompt user -> run agent -> display results -> repeat.
#
# ## Design Decisions
# - Environment validation runs at import time (fail fast)
# - Tracks the latest composition plan via extract_latest_plan, which scans
#   the full conversation history (compose_plan calls happen in intermediate
#   agent iterations, not in the final end_turn response)
# - saved_songs set prevents duplicate companion files when the history
#   is re-scanned on subsequent turns
# - The agent handles all creative logic; the CLI just displays and prompts

import json
import os

from dotenv import load_dotenv

load_dotenv()

from src.shell.environment import OUTPUT_DIR, validate_environment

validate_environment()

from src.agent.loop import run_agent
from src.core.composition import extract_latest_plan, save_lyrics_and_metadata


def main():
    print("\n  Opus Composer — Powered by Claude Opus 4.6 + ElevenLabs\n")

    conversation_history = []
    saved_songs: set[str] = set()

    while True:
        try:
            user_input = input("What do you want to hear? (or 'quit' to exit)\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        if user_input.lower() in ("quit", "exit", "q"):
            break
        if not user_input:
            continue

        response, conversation_history = run_agent(user_input, conversation_history)

        # Print all text blocks from the response
        for block in response.content:
            if hasattr(block, "text"):
                print(f"\n{block.text}")

        # Scan full history for the latest compose_plan (it lives in
        # intermediate agent iterations, not in the final end_turn response)
        last_plan, last_metadata = extract_latest_plan(conversation_history)

        # If a song was generated, save companion files
        _save_companion_files(conversation_history, last_plan, last_metadata, saved_songs)


def _save_companion_files(
    conversation_history: list,
    last_plan: dict | None,
    last_metadata: dict | None,
    saved_songs: set[str],
) -> None:
    """Check conversation history for newly generated songs and save lyrics/metadata.

    Uses saved_songs to avoid re-writing companion files for songs that were
    already processed in a previous turn.
    """
    if not last_plan:
        return

    for msg in conversation_history:
        if msg["role"] != "user" or not isinstance(msg["content"], list):
            continue
        for tr in msg["content"]:
            if not isinstance(tr, dict) or tr.get("type") != "tool_result":
                continue
            try:
                result = json.loads(tr.get("content"))
            except (json.JSONDecodeError, TypeError):
                continue
            if (
                result.get("status") == "success"
                and "file" in result
                and result["file"].startswith(os.path.join(OUTPUT_DIR, "song_"))
                and result["file"] not in saved_songs
            ):
                files = save_lyrics_and_metadata(
                    last_plan, last_metadata or {}, result["file"]
                )
                saved_songs.add(result["file"])
                print(f"  {files['lyrics_file']}")
                print(f"  {files['metadata_file']}")


if __name__ == "__main__":
    main()
