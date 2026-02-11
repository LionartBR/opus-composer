#! src/shell/elevenlabs.py
#
# ElevenLabs API clients for music generation, sound effects, and TTS.
#
# ## Invariants
# - All functions return {"status": "success", ...} or {"status": "error", ...}
# - Audio files are saved to the OUTPUT_DIR as binary MP3
# - Uses raw requests (not the elevenlabs SDK) for transparency
#
# ## Design Decisions
# - 300s timeout for music generation (API can take 30-120+ seconds)
# - 60s timeout for SFX and TTS (much faster endpoints)
# - Error responses may be JSON or HTML; _safe_parse_error handles both

import json
import logging
import os
import time
import uuid

import requests

from src.shell.environment import OUTPUT_DIR

logger = logging.getLogger(__name__)

MUSIC_GENERATION_TIMEOUT = 300  # 5 minutes max


def generate_music(params: dict, api_key: str) -> dict:
    """Generate a complete song via the ElevenLabs Music API.

    Supports two modes:
    - composition_plan: granular control with sections, styles, lyrics
    - prompt: quick generation from a text description
    """
    url = "https://api.elevenlabs.io/v1/music"
    headers = {"xi-api-key": api_key, "Content-Type": "application/json"}

    if params["mode"] == "composition_plan":
        body = {
            "composition_plan": params["composition_plan"],
            "respect_sections_durations": params.get(
                "respect_sections_durations", True
            ),
            "model_id": "music_v1",
        }
    else:
        body = {
            "prompt": params["prompt"],
            "music_length_ms": params.get("music_length_ms", 120000),
            "force_instrumental": params.get("force_instrumental", False),
            "model_id": "music_v1",
        }

    try:
        logger.info(f"Starting music generation (mode={params.get('mode', '?')})")
        response = requests.post(
            url, json=body, headers=headers, timeout=MUSIC_GENERATION_TIMEOUT
        )
        response.raise_for_status()

        filename = os.path.join(
            OUTPUT_DIR, f"song_{int(time.time())}_{uuid.uuid4().hex[:6]}.mp3"
        )
        with open(filename, "wb") as f:
            f.write(response.content)

        logger.info(f"Music generated: {filename} ({len(response.content)} bytes)")
        return {
            "status": "success",
            "file": filename,
            "size_bytes": len(response.content),
        }

    except requests.exceptions.Timeout:
        logger.warning("Music generation timed out after 5 minutes")
        return {
            "status": "error",
            "detail": "Music generation timed out after 5 minutes",
        }
    except requests.exceptions.HTTPError as e:
        error_detail = _safe_parse_error(e.response)
        return {
            "status": "error",
            "detail": error_detail,
            "status_code": e.response.status_code,
        }
    except requests.exceptions.RequestException as e:
        logger.error(f"Music generation request failed: {e}")
        return {"status": "error", "detail": str(e)}


def generate_sfx(params: dict, api_key: str) -> dict:
    """Generate sound effects via the ElevenLabs Sound Effects API."""
    url = "https://api.elevenlabs.io/v1/sound-generation"
    headers = {"xi-api-key": api_key, "Content-Type": "application/json"}
    body = {
        "text": params["description"],
        "prompt_influence": params.get("prompt_influence", 0.3),
        "model_id": "eleven_text_to_sound_v2",
    }

    if "duration_seconds" in params:
        body["duration_seconds"] = params["duration_seconds"]
    if params.get("loop", False):
        body["loop"] = True

    try:
        logger.info(f"Starting SFX generation: {params.get('description', '?')[:80]}")
        response = requests.post(url, json=body, headers=headers, timeout=60)
        response.raise_for_status()

        filename = os.path.join(
            OUTPUT_DIR, f"sfx_{int(time.time())}_{uuid.uuid4().hex[:6]}.mp3"
        )
        with open(filename, "wb") as f:
            f.write(response.content)

        logger.info(f"SFX generated: {filename} ({len(response.content)} bytes)")
        return {
            "status": "success",
            "file": filename,
            "size_bytes": len(response.content),
        }

    except requests.exceptions.Timeout:
        logger.warning("SFX generation timed out")
        return {"status": "error", "detail": "SFX generation timed out"}
    except requests.exceptions.HTTPError as e:
        error_detail = _safe_parse_error(e.response)
        return {
            "status": "error",
            "detail": error_detail,
            "status_code": e.response.status_code,
        }
    except requests.exceptions.RequestException as e:
        logger.error(f"SFX generation request failed: {e}")
        return {"status": "error", "detail": str(e)}


def narrate(params: dict, api_key: str) -> dict:
    """Generate spoken narration via the ElevenLabs TTS API."""
    voice_id = params.get("voice_id", "21m00Tcm4TlvDq8ikWAM")
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {"xi-api-key": api_key, "Content-Type": "application/json"}
    body = {
        "text": params["text"],
        "model_id": params.get("model_id", "eleven_multilingual_v2"),
    }

    if "voice_settings" in params:
        body["voice_settings"] = params["voice_settings"]
    if "language_code" in params:
        body["language_code"] = params["language_code"]

    try:
        logger.info(f"Starting narration ({len(params.get('text', ''))} chars)")
        response = requests.post(url, json=body, headers=headers, timeout=60)
        response.raise_for_status()

        filename = os.path.join(
            OUTPUT_DIR, f"narration_{int(time.time())}_{uuid.uuid4().hex[:6]}.mp3"
        )
        with open(filename, "wb") as f:
            f.write(response.content)

        logger.info(
            f"Narration generated: {filename} ({len(response.content)} bytes)"
        )
        return {
            "status": "success",
            "file": filename,
            "size_bytes": len(response.content),
        }

    except requests.exceptions.Timeout:
        logger.warning("Narration timed out")
        return {"status": "error", "detail": "Narration timed out"}
    except requests.exceptions.HTTPError as e:
        error_detail = _safe_parse_error(e.response)
        return {
            "status": "error",
            "detail": error_detail,
            "status_code": e.response.status_code,
        }
    except requests.exceptions.RequestException as e:
        logger.error(f"Narration request failed: {e}")
        return {"status": "error", "detail": str(e)}


def _safe_parse_error(response) -> str:
    """Safely parse error response -- may be JSON or HTML. Always returns a string."""
    if response is None:
        return "Unknown error (no response)"
    try:
        return json.dumps(response.json())
    except (ValueError, AttributeError):
        return response.text[:500] if response.text else "Unknown error"
