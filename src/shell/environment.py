#! src/shell/environment.py
#
# Startup validation: checks all required dependencies before the agent runs.
#
# ## Design Decisions
# - Collects ALL missing items before raising, so the user sees everything
#   they need to fix in one error message (not one at a time).

import os
import shutil


def validate_environment() -> None:
    """Check all required dependencies before starting.

    Raises EnvironmentError listing all missing items if any are absent.
    """
    errors = []
    if not os.environ.get("ANTHROPIC_API_KEY"):
        errors.append("ANTHROPIC_API_KEY not set")
    if not os.environ.get("ELEVENLABS_API_KEY"):
        errors.append("ELEVENLABS_API_KEY not set")
    if not shutil.which("ffmpeg"):
        errors.append("ffmpeg not found in PATH")
    if not shutil.which("ffprobe"):
        errors.append("ffprobe not found in PATH")
    if errors:
        raise EnvironmentError(
            "Missing requirements:\n" + "\n".join(f"  - {e}" for e in errors)
        )


OUTPUT_DIR = "output"
os.makedirs(OUTPUT_DIR, exist_ok=True)
