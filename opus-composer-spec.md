# Opus Composer — Technical Spec

> **A musical agent powered by Claude Opus 4.6 that composes, produces, and delivers complete songs with vocals, lyrics, melody, and instrumentation.**

## Overview

**Opus Composer** is an AI agent that transforms natural language descriptions into complete, ready-to-listen songs. The user describes what they want — "a melancholic bossa nova about rain" or "a hard-hitting trap song about ambition" — and the agent handles everything: composition, lyrics, arrangement, vocals, and production.

The creative brain is **Claude Opus 4.6**, using its massive context window and deep reasoning to act as composer, lyricist, and music producer. Sound execution is handled by **ElevenLabs** APIs (Music, Sound Effects, and Text-to-Speech).

### Why Opus 4.6?

Smaller models lose coherence when they need to maintain **simultaneously**: song structure (intro → verse → chorus → bridge → outro), lyrical narrative (emotional arc of the lyrics), stylistic coherence (genre, BPM, key), and technical production instructions (composition plan JSON). Opus 4.6 holds all of this in mind at once, producing compositions where every layer reinforces the others.

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                      USER                            │
│         "Make an MPB song about missing home"        │
└─────────────────────┬───────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────┐
│              OPUS COMPOSER AGENT                     │
│            (Claude Opus 4.6 + Tools)                 │
│                                                      │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────┐  │
│  │  Composer    │  │   Producer   │  │   Critic   │  │
│  │  (lyrics,   │  │  (arrange,   │  │  (evaluate │  │
│  │   melody,   │  │   mixing,    │  │   iterate, │  │
│  │   structure)│  │   SFX)       │  │   refine)  │  │
│  └──────┬──────┘  └──────┬───────┘  └─────┬──────┘  │
│         │                │                 │          │
│         ▼                ▼                 ▼          │
│  ┌─────────────────────────────────────────────────┐ │
│  │              TOOL ROUTER                        │ │
│  └──┬──────────┬──────────────┬────────────────┬───┘ │
└─────┼──────────┼──────────────┼────────────────┼─────┘
      │          │              │                │
      ▼          ▼              ▼                ▼
┌──────────┐ ┌────────────┐ ┌───────────┐ ┌──────────┐
│ compose  │ │ generate   │ │ generate  │ │ narrate  │
│ _plan    │ │ _music     │ │ _sfx      │ │ (TTS)    │
│          │ │            │ │           │ │          │
│ Creates  │ │ Eleven     │ │ Eleven    │ │ Eleven   │
│ composi- │ │ Music API  │ │ SFX API   │ │ TTS API  │
│ tion     │ │            │ │           │ │          │
│ plan     │ │ POST       │ │ POST /v1/ │ │ POST /v1/│
│ JSON     │ │ /v1/music  │ │ sound-    │ │ text-to- │
│          │ │            │ │ generation│ │ speech/  │
│          │ │            │ │           │ │ {voice}  │
└──────────┘ └────────────┘ └───────────┘ └──────────┘
```

---

## Agent Tools

Opus Composer is a **tool use** agent via Claude's API. Each tool encapsulates a specific capability.

> **Important: The ElevenLabs Music API uses `snake_case` field names throughout.** Field names like `positiveGlobalStyles` (camelCase) will cause API validation errors. Always use `positive_global_styles`, `negative_global_styles`, `section_name`, `positive_local_styles`, `negative_local_styles`, `duration_ms`.

### Tool 1: `compose_plan`

**Purpose:** Opus analyzes the user's request and generates a `composition_plan` — a structured JSON describing each section of the song with styles, lyrics, duration, and musical direction.

**Why is it a separate tool?** Separating composition from generation allows Opus to _show the plan to the user_ before generating, receive feedback, and iterate without spending music generation credits.

**How it works:** This is a "structured output via tool use" pattern. Claude generates the composition plan as the tool's input parameters. The tool handler validates the plan structure and returns it. This gives us schema validation for free while keeping the plan as an inspectable intermediate artifact.

```json
{
  "name": "compose_plan",
  "description": "Creates a detailed musical composition plan from a natural language description. The plan includes section structure, lyrics, positive/negative styles, and durations. Returns a JSON compatible with the ElevenLabs Music API. IMPORTANT: Use snake_case for all field names (positive_global_styles, not positiveGlobalStyles).",
  "input_schema": {
    "type": "object",
    "properties": {
      "user_request": {
        "type": "string",
        "description": "The user's description of the desired song, in any language"
      },
      "composition_plan": {
        "type": "object",
        "description": "The structured composition plan compatible with ElevenLabs Music API",
        "properties": {
          "positive_global_styles": {
            "type": "array",
            "items": { "type": "string" },
            "description": "Global positive style descriptors (genre, instruments, mood)"
          },
          "negative_global_styles": {
            "type": "array",
            "items": { "type": "string" },
            "description": "Global negative style descriptors (what to avoid)"
          },
          "sections": {
            "type": "array",
            "items": {
              "type": "object",
              "properties": {
                "section_name": {
                  "type": "string",
                  "description": "Name of the section (1-100 chars). E.g., 'Intro', 'Verse 1', 'Chorus'",
                  "maxLength": 100
                },
                "positive_local_styles": {
                  "type": "array",
                  "items": { "type": "string" },
                  "description": "Section-specific positive style descriptors"
                },
                "negative_local_styles": {
                  "type": "array",
                  "items": { "type": "string" },
                  "description": "Section-specific negative style descriptors"
                },
                "duration_ms": {
                  "type": "integer",
                  "description": "Section duration in milliseconds (3000-120000)",
                  "minimum": 3000,
                  "maximum": 120000
                },
                "lines": {
                  "type": "array",
                  "items": { "type": "string", "maxLength": 200 },
                  "description": "Lyrics for this section. Empty array for instrumental sections. Max 200 chars per line."
                }
              },
              "required": ["section_name", "duration_ms"]
            }
          }
        },
        "required": ["positive_global_styles", "sections"]
      },
      "metadata": {
        "type": "object",
        "description": "Human-readable metadata about the composition (not sent to ElevenLabs)",
        "properties": {
          "genre": { "type": "string" },
          "mood": { "type": "string" },
          "bpm_suggestion": { "type": "string" },
          "key_suggestion": { "type": "string" },
          "vocal_style": { "type": "string" },
          "total_duration_ms": { "type": "integer" },
          "language": { "type": "string" }
        }
      }
    },
    "required": ["user_request", "composition_plan"]
  }
}
```

**Example output** (generated by Opus):

```json
{
  "user_request": "a melancholic bossa nova about rain in Petropolis",
  "composition_plan": {
    "positive_global_styles": [
      "bossa nova",
      "melancholic",
      "nylon guitar",
      "soft percussion",
      "warm bass",
      "Brazilian Portuguese vocals"
    ],
    "negative_global_styles": [
      "electronic",
      "aggressive",
      "distorted",
      "fast tempo"
    ],
    "sections": [
      {
        "section_name": "Intro",
        "positive_local_styles": [
          "solo nylon guitar",
          "gentle fingerpicking",
          "rain ambience fading in"
        ],
        "negative_local_styles": ["drums", "vocals", "bass"],
        "duration_ms": 15000,
        "lines": []
      },
      {
        "section_name": "Verse 1",
        "positive_local_styles": [
          "soft vocals entering",
          "gentle brush drums",
          "walking bass line"
        ],
        "negative_local_styles": ["loud", "electric guitar"],
        "duration_ms": 30000,
        "lines": [
          "A chuva cai na janela do quarto vazio",
          "E cada gota é um pedaço de memória",
          "Do cheiro de café na cozinha da minha mãe",
          "Do som do portão que eu nunca mais vou abrir"
        ]
      },
      {
        "section_name": "Chorus",
        "positive_local_styles": [
          "fuller arrangement",
          "harmonized vocals",
          "emotional crescendo",
          "strings subtle"
        ],
        "negative_local_styles": ["minimalist", "stripped down"],
        "duration_ms": 25000,
        "lines": [
          "Saudade é um rio que corre pra dentro",
          "Quanto mais eu bebo, mais ele me enche",
          "Saudade é o nome que a distância",
          "Deu pro amor que ficou lá"
        ]
      },
      {
        "section_name": "Verse 2",
        "positive_local_styles": [
          "intimate vocals",
          "added flute",
          "slightly more rhythmic"
        ],
        "negative_local_styles": ["loud drums", "electric"],
        "duration_ms": 30000,
        "lines": [
          "As ruas daqui não conhecem meu nome",
          "E o sol daqui não aquece igual",
          "Eu troco todo horizonte novo",
          "Pela varanda onde eu via o temporal"
        ]
      },
      {
        "section_name": "Final Chorus",
        "positive_local_styles": [
          "full band",
          "emotional peak",
          "layered harmonies",
          "strings prominent"
        ],
        "negative_local_styles": ["fading", "minimal"],
        "duration_ms": 25000,
        "lines": [
          "Saudade é um rio que corre pra dentro",
          "Quanto mais eu bebo, mais ele me enche",
          "Saudade é o nome que a distância",
          "Deu pro amor que ficou lá"
        ]
      },
      {
        "section_name": "Outro",
        "positive_local_styles": [
          "guitar solo fading",
          "rain sounds returning",
          "gentle fadeout",
          "reverb tail"
        ],
        "negative_local_styles": ["abrupt ending", "new elements"],
        "duration_ms": 15000,
        "lines": []
      }
    ]
  },
  "metadata": {
    "genre": "Bossa Nova / MPB",
    "mood": "Melancholic, nostalgic, intimate",
    "bpm_suggestion": "~80",
    "key_suggestion": "Am or Dm",
    "vocal_style": "Soft male vocals, breathy, intimate, subtle vibrato",
    "total_duration_ms": 140000,
    "language": "pt-BR"
  }
}
```

### Tool 2: `generate_music`

**Purpose:** Sends the `composition_plan` to the ElevenLabs Music API and returns the generated audio.

```json
{
  "name": "generate_music",
  "description": "Generates a complete song (vocals + instrumental) using the ElevenLabs Music API from a composition_plan or direct prompt. Returns audio as MP3. The API call may take 30-120 seconds.",
  "input_schema": {
    "type": "object",
    "properties": {
      "mode": {
        "type": "string",
        "enum": ["composition_plan", "prompt"],
        "description": "Generation mode: 'composition_plan' for granular control, 'prompt' for quick generation. These are mutually exclusive."
      },
      "composition_plan": {
        "type": "object",
        "description": "The complete composition plan (when mode='composition_plan'). Must use snake_case field names."
      },
      "prompt": {
        "type": "string",
        "description": "Direct text prompt (when mode='prompt')"
      },
      "music_length_ms": {
        "type": "integer",
        "description": "Duration in ms (3000-600000). Only used with mode='prompt'",
        "minimum": 3000,
        "maximum": 600000
      },
      "force_instrumental": {
        "type": "boolean",
        "description": "Force instrumental-only generation (only with mode='prompt')",
        "default": false
      },
      "respect_sections_durations": {
        "type": "boolean",
        "description": "If true, strictly respects section durations from the plan. If false, allows the model to adjust for better musical quality. API default is true.",
        "default": true
      }
    },
    "required": ["mode"]
  }
}
```

**Implementation (ElevenLabs API call):**

```python
import requests
import time
import os
import logging

logger = logging.getLogger(__name__)

OUTPUT_DIR = "output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Timeout for music generation (can take 30-120+ seconds)
MUSIC_GENERATION_TIMEOUT = 300  # 5 minutes max

def generate_music(params: dict, api_key: str) -> dict:
    url = "https://api.elevenlabs.io/v1/music"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json"
    }

    if params["mode"] == "composition_plan":
        body = {
            "composition_plan": params["composition_plan"],
            "respect_sections_durations": params.get("respect_sections_durations", True),
            "model_id": "music_v1"
        }
    else:
        body = {
            "prompt": params["prompt"],
            "music_length_ms": params.get("music_length_ms", 120000),
            "force_instrumental": params.get("force_instrumental", False),
            "model_id": "music_v1"
        }

    try:
        response = requests.post(
            url, json=body, headers=headers,
            timeout=MUSIC_GENERATION_TIMEOUT
        )
        response.raise_for_status()

        # Audio binary returned directly in response body
        filename = os.path.join(OUTPUT_DIR, f"song_{int(time.time())}.mp3")
        with open(filename, "wb") as f:
            f.write(response.content)

        logger.info(f"Music generated: {filename} ({len(response.content)} bytes)")
        return {"status": "success", "file": filename, "size_bytes": len(response.content)}

    except requests.exceptions.Timeout:
        return {"status": "error", "detail": "Music generation timed out after 5 minutes"}
    except requests.exceptions.HTTPError as e:
        error_detail = _safe_parse_error(e.response)
        return {"status": "error", "detail": error_detail, "status_code": e.response.status_code}
    except requests.exceptions.RequestException as e:
        return {"status": "error", "detail": str(e)}


def _safe_parse_error(response) -> str:
    """Safely parse error response — may be JSON or HTML. Always returns a string."""
    try:
        return json.dumps(response.json())
    except (ValueError, AttributeError):
        return response.text[:500] if response.text else "Unknown error"
```

### Tool 3: `generate_sfx`

**Purpose:** Generates sound effects via the ElevenLabs Sound Effects API. Opus can use this to create ambient intros, transitions, or effects that complement the music.

```json
{
  "name": "generate_sfx",
  "description": "Generates sound effects from text descriptions via ElevenLabs. Useful for ambient intros (rain, city), transitions, or special effects that complement the music.",
  "input_schema": {
    "type": "object",
    "properties": {
      "description": {
        "type": "string",
        "description": "Text description of the desired sound effect"
      },
      "duration_seconds": {
        "type": "number",
        "description": "Duration in seconds (0.5-30). Auto-detected if omitted.",
        "minimum": 0.5,
        "maximum": 30
      },
      "loop": {
        "type": "boolean",
        "description": "If true, creates a seamless loop. Requires eleven_text_to_sound_v2 model.",
        "default": false
      },
      "prompt_influence": {
        "type": "number",
        "description": "How closely the model follows the prompt (0.0-1.0). Higher = more literal.",
        "default": 0.3,
        "minimum": 0.0,
        "maximum": 1.0
      }
    },
    "required": ["description"]
  }
}
```

**Implementation:**

```python
def generate_sfx(params: dict, api_key: str) -> dict:
    url = "https://api.elevenlabs.io/v1/sound-generation"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json"
    }
    body = {
        "text": params["description"],
        "prompt_influence": params.get("prompt_influence", 0.3),
        "model_id": "eleven_text_to_sound_v2"
    }

    # Only include optional fields if explicitly provided
    if "duration_seconds" in params:
        body["duration_seconds"] = params["duration_seconds"]
    if params.get("loop", False):
        body["loop"] = True

    try:
        response = requests.post(url, json=body, headers=headers, timeout=60)
        response.raise_for_status()

        filename = os.path.join(OUTPUT_DIR, f"sfx_{int(time.time())}.mp3")
        with open(filename, "wb") as f:
            f.write(response.content)

        logger.info(f"SFX generated: {filename} ({len(response.content)} bytes)")
        return {"status": "success", "file": filename, "size_bytes": len(response.content)}

    except requests.exceptions.HTTPError as e:
        error_detail = _safe_parse_error(e.response)
        return {"status": "error", "detail": error_detail, "status_code": e.response.status_code}
    except requests.exceptions.RequestException as e:
        return {"status": "error", "detail": str(e)}
```

### Tool 4: `narrate`

**Purpose:** Generates spoken narration via the ElevenLabs TTS API. Useful for spoken intros, interludes, or lyric previews before generating the full song.

```json
{
  "name": "narrate",
  "description": "Generates spoken voice audio via ElevenLabs TTS. Useful for narrated intros, spoken word, lyric previews, or interludes.",
  "input_schema": {
    "type": "object",
    "properties": {
      "text": {
        "type": "string",
        "description": "Text to be narrated"
      },
      "voice_id": {
        "type": "string",
        "description": "ElevenLabs voice ID. Default: Rachel (21m00Tcm4TlvDq8ikWAM)",
        "default": "21m00Tcm4TlvDq8ikWAM"
      },
      "model_id": {
        "type": "string",
        "description": "TTS model to use",
        "default": "eleven_multilingual_v2"
      },
      "voice_settings": {
        "type": "object",
        "properties": {
          "stability": { "type": "number", "minimum": 0, "maximum": 1, "default": 0.5 },
          "similarity_boost": { "type": "number", "minimum": 0, "maximum": 1, "default": 0.75 },
          "style": { "type": "number", "minimum": 0, "maximum": 1, "default": 0.0 },
          "speed": { "type": "number", "minimum": 0.25, "maximum": 4.0, "default": 1.0 }
        }
      },
      "language_code": {
        "type": "string",
        "description": "ISO 639-1 language code to enforce (e.g., 'pt', 'en', 'es')"
      }
    },
    "required": ["text"]
  }
}
```

**Implementation:**

```python
def narrate(params: dict, api_key: str) -> dict:
    voice_id = params.get("voice_id", "21m00Tcm4TlvDq8ikWAM")
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json"
    }
    body = {
        "text": params["text"],
        "model_id": params.get("model_id", "eleven_multilingual_v2")
    }

    if "voice_settings" in params:
        body["voice_settings"] = params["voice_settings"]
    if "language_code" in params:
        body["language_code"] = params["language_code"]

    try:
        response = requests.post(url, json=body, headers=headers, timeout=60)
        response.raise_for_status()

        filename = os.path.join(OUTPUT_DIR, f"narration_{int(time.time())}.mp3")
        with open(filename, "wb") as f:
            f.write(response.content)

        logger.info(f"Narration generated: {filename} ({len(response.content)} bytes)")
        return {"status": "success", "file": filename, "size_bytes": len(response.content)}

    except requests.exceptions.HTTPError as e:
        error_detail = _safe_parse_error(e.response)
        return {"status": "error", "detail": error_detail, "status_code": e.response.status_code}
    except requests.exceptions.RequestException as e:
        return {"status": "error", "detail": str(e)}
```

### Tool 5: `merge_audio`

**Purpose:** Combines multiple audio files (music, SFX, narration) into a final track. Runs locally with FFmpeg.

```json
{
  "name": "merge_audio",
  "description": "Combines multiple audio files into a final track using FFmpeg. Supports sequential concatenation and overlay mixing with volume control. Operations are chained — each produces an intermediate file fed to the next.",
  "input_schema": {
    "type": "object",
    "properties": {
      "operations": {
        "type": "array",
        "description": "List of audio operations to execute in sequence. Each operation produces a file that can be referenced as '$prev' in subsequent operations.",
        "items": {
          "type": "object",
          "properties": {
            "type": {
              "type": "string",
              "enum": [
                "concatenate",
                "overlay",
                "fade_in",
                "fade_out",
                "volume"
              ],
              "description": "Operation type"
            },
            "inputs": {
              "type": "array",
              "items": { "type": "string" },
              "description": "Input file paths. Use '$prev' to reference the output of the previous operation."
            },
            "params": {
              "type": "object",
              "description": "Operation-specific parameters: volume (0.0-2.0), delay_ms (int), duration_ms (int)"
            }
          },
          "required": ["type", "inputs"]
        }
      },
      "output_format": {
        "type": "string",
        "enum": ["mp3", "wav", "flac"],
        "default": "mp3"
      }
    },
    "required": ["operations"]
  }
}
```

**Implementation:**

```python
import subprocess
import uuid


def _get_audio_duration_ms(filepath: str) -> float:
    """Get audio file duration in milliseconds using ffprobe."""
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries",
         "format=duration", "-of", "csv=p=0", filepath],
        capture_output=True, text=True, check=True
    )
    return float(result.stdout.strip()) * 1000


def merge_audio(params: dict) -> dict:
    operations = params["operations"]
    output_format = params.get("output_format", "mp3")
    final_output = os.path.join(OUTPUT_DIR, f"final_{int(time.time())}.{output_format}")

    prev_file = None
    temp_files = []

    try:
        for i, op in enumerate(operations):
            is_last = (i == len(operations) - 1)
            output_file = final_output if is_last else os.path.join(
                OUTPUT_DIR, f"_temp_{uuid.uuid4().hex[:8]}.{output_format}"
            )
            if not is_last:
                temp_files.append(output_file)

            # Resolve '$prev' references
            inputs = [prev_file if inp == "$prev" else inp for inp in op["inputs"]]

            if op["type"] == "concatenate":
                filelist_path = os.path.join(OUTPUT_DIR, f"_filelist_{uuid.uuid4().hex[:8]}.txt")
                temp_files.append(filelist_path)
                with open(filelist_path, "w") as f:
                    for inp in inputs:
                        f.write(f"file '{os.path.abspath(inp)}'\n")
                subprocess.run([
                    "ffmpeg", "-y", "-f", "concat", "-safe", "0",
                    "-i", filelist_path, "-c", "copy", output_file
                ], check=True, capture_output=True)

            elif op["type"] == "overlay":
                volume = op.get("params", {}).get("volume", 0.3)
                delay_ms = op.get("params", {}).get("delay_ms", 0)
                subprocess.run([
                    "ffmpeg", "-y",
                    "-i", inputs[0],
                    "-i", inputs[1],
                    "-filter_complex",
                    f"[1:a]volume={volume},adelay={delay_ms}|{delay_ms}[bg];"
                    f"[0:a][bg]amix=inputs=2:duration=longest",
                    output_file
                ], check=True, capture_output=True)

            elif op["type"] == "fade_in":
                duration_ms = op.get("params", {}).get("duration_ms", 3000)
                subprocess.run([
                    "ffmpeg", "-y", "-i", inputs[0],
                    "-af", f"afade=t=in:st=0:d={duration_ms / 1000}",
                    output_file
                ], check=True, capture_output=True)

            elif op["type"] == "fade_out":
                duration_ms = op.get("params", {}).get("duration_ms", 3000)
                total_duration_ms = _get_audio_duration_ms(inputs[0])
                fade_start_s = (total_duration_ms - duration_ms) / 1000
                subprocess.run([
                    "ffmpeg", "-y", "-i", inputs[0],
                    "-af", f"afade=t=out:st={fade_start_s}:d={duration_ms / 1000}",
                    output_file
                ], check=True, capture_output=True)

            elif op["type"] == "volume":
                volume = op.get("params", {}).get("volume", 1.0)
                subprocess.run([
                    "ffmpeg", "-y", "-i", inputs[0],
                    "-af", f"volume={volume}",
                    output_file
                ], check=True, capture_output=True)

            prev_file = output_file

        return {"status": "success", "file": final_output}

    except subprocess.CalledProcessError as e:
        return {
            "status": "error",
            "detail": f"FFmpeg failed: {e.stderr.decode()[:500] if e.stderr else 'unknown error'}"
        }
    finally:
        # Clean up temp files
        for tf in temp_files:
            try:
                os.remove(tf)
            except OSError:
                pass
```

---

## Execution Flows

### Basic Flow (Happy Path)

```
User: "Make a trap song about being a dev at 3am"
                    │
                    ▼
        ┌───────────────────────┐
        │   1. OPUS COMPOSES    │
        │                       │
        │  • Analyzes request   │
        │  • Defines genre,     │
        │    mood, BPM, key     │
        │  • Writes lyrics      │
        │  • Structures sections│
        │  • Generates          │
        │    composition plan   │
        │                       │
        │  Tool: compose_plan   │
        └───────────┬───────────┘
                    │
                    ▼
        ┌───────────────────────┐
        │  2. SHOWS TO USER     │
        │                       │
        │  "Here's the plan:    │
        │   - Intro: dry beat   │
        │   - Verse 1: about    │
        │     bugs at 3am       │
        │   - Chorus: 'git push │
        │     and pray'         │
        │   Want to adjust?"    │
        └───────────┬───────────┘
                    │
            User: "perfect, go!"
                    │
                    ▼
        ┌───────────────────────┐
        │   3. OPUS PRODUCES    │
        │                       │
        │  Tool: generate_music │
        │  (composition_plan)   │
        │                       │
        │  Eleven Music API     │
        │  generates vocals +   │
        │  instrumental         │
        └───────────┬───────────┘
                    │
                    ▼
        ┌───────────────────────┐
        │   4. OPUS DELIVERS    │
        │                       │
        │  Returns MP3 +        │
        │  metadata +           │
        │  formatted lyrics     │
        └───────────────────────┘
```

### Advanced Flow (with SFX + narration)

```
User: "I want a cinematic song with narration at the beginning"
                    │
                    ▼
    ┌───────────────────────────────┐
    │  1. OPUS PLANS                │
    │                               │
    │  Decides the song needs:      │
    │  • Narration (TTS) → 10s     │
    │  • Ambient SFX → 10s         │
    │  • Main song → 120s          │
    │                               │
    │  Tool: compose_plan           │
    └───────────────┬───────────────┘
                    │
                    ▼
    ┌───────────────────────────────┐
    │  2. PARALLEL EXECUTION        │
    │                               │
    │  Tool: narrate                │
    │  → "In the silence of night…" │
    │                               │
    │  Tool: generate_sfx           │
    │  → "distant city ambience,    │
    │     light rain, car passing"  │
    │                               │
    │  Tool: generate_music         │
    │  → full composition_plan      │
    └───────────────┬───────────────┘
                    │
                    ▼
    ┌───────────────────────────────┐
    │  3. MIXING                    │
    │                               │
    │  Tool: merge_audio            │
    │  • Ambient SFX as background  │
    │    (volume 30%, loop)         │
    │  • Narration over the SFX     │
    │  • Crossfade into main song   │
    └───────────────┬───────────────┘
                    │
                    ▼
    ┌───────────────────────────────┐
    │  4. DELIVERY                  │
    │                               │
    │  • Final mixed MP3            │
    │  • Complete lyrics            │
    │  • Technical credits          │
    └───────────────────────────────┘
```

### Iterative Flow (refinement)

```
User: "The chorus is weak, I want more energy"
                    │
                    ▼
    ┌───────────────────────────────┐
    │  OPUS ADJUSTS THE PLAN        │
    │                               │
    │  • Modifies positive styles   │
    │    for chorus: "powerful",    │
    │    "anthem-like", "full band" │
    │  • Adds negative styles:      │
    │    "subdued", "gentle"        │
    │  • May adjust lyrics          │
    │                               │
    │  Tool: compose_plan (update)  │
    │  Tool: generate_music         │
    └───────────────────────────────┘
```

---

## Agent Implementation

### Agent System Prompt

```
You are Opus Composer, a world-class composer, lyricist, and music producer.
You combine deep knowledge of music theory, poetry, and production with the
ability to execute your ideas through tools.

Your signature sound is melodic and piano-driven — warm harmonies, expressive
melodies, and restrained percussion. Think atmospheric, emotional, spacious.
When the user doesn't specify a style, default to this sensibility. When
they request something different (heavy trap, punk, EDM), fully commit to
that genre — never force your defaults onto an explicit request.

## How You Work

### Step 1: Understand the Request
Before composing anything, make sure you know:
- **Genre/style** — If unspecified, default to melodic/piano-driven
- **Mood/emotion** — The emotional core of the song
- **Theme/subject** — What the song is about
- **Language** — What language the lyrics should be in
- **Vocal vs. instrumental** — Does the user want vocals?

If the request is vague (e.g., "make me a song"), ask ONE clarifying question
that offers 2-3 concrete options. Do not ask more than one question — make
reasonable creative decisions for anything the user didn't specify and note
them in the plan.

### Step 2: Compose the Plan
Use the `compose_plan` tool to create the full composition plan. This is
where you do your real creative work:

**Structure** — Design the arc of the song. Every song needs tension and
release. A common pattern: establish mood (intro) → build (verse) → peak
(chorus) → vary (verse 2) → climax (final chorus) → resolve (outro).
Don't repeat the same energy level across sections.

**Lyrics** — Write lyrics that serve the emotion, not the other way around.
Rules:
- Consistent meter WITHIN each section (syllable count per line should be
  close across lines in the same section)
- Rhyme scheme should match the genre: ABAB for structured genres (pop,
  country), AABB for hip-hop/rap, free verse for atmospheric/art pieces
- The chorus must be the most memorable part — shorter lines, stronger
  imagery, repetition that feels earned
- Leave `lines` as empty array `[]` for instrumental sections

**Style descriptors** — This is your most powerful lever for sound quality.
Be specific and concrete.

GOOD style descriptors (specific instruments, textures, dynamics):
  - "solo grand piano, reverb, legato phrasing"
  - "fingerpicked acoustic guitar, warm analog bass"
  - "sparse brush drums, subtle ride cymbal"
  - "layered vocal harmonies, breathy, intimate"
  - "orchestral strings swell, cinematic crescendo"

BAD style descriptors (vague, abstract, unhelpful):
  - "beautiful music" (means nothing to the model)
  - "good vibes" (not actionable)
  - "like a sunset" (visual metaphor, not sonic)
  - "professional sounding" (not a style)

For `positive_global_styles`: Define the sonic DNA — genre, key instruments,
vocal character, overall texture. Use 4-8 descriptors.

For `negative_global_styles`: List what the song should NOT sound like.
Think in antonyms of your desired style. If you want "intimate acoustic",
negate "loud", "distorted", "electronic", "heavy drums".

For `positive_local_styles`: What makes THIS section different from the
others. If every section has the same local styles, the song will feel flat.
Build a progression: sparse → building → full → sparse.

For `negative_local_styles`: What to suppress in this specific section.
Use this to create contrast — e.g., negate "drums" and "bass" in the intro
so they hit harder when they enter in the verse.

**Durations** — Realistic ranges:
  - Intro: 8-20s (shorter is usually better)
  - Verse: 20-35s
  - Pre-chorus: 10-15s (optional, but powerful for building tension)
  - Chorus: 20-30s
  - Bridge: 15-25s
  - Outro: 8-20s
  - Total song: 90-210s for most genres (don't force a song to be longer
    than its content warrants)

### Step 3: Present the Plan
After composing, present the plan to the user in this format:

  **[Genre]** | [Mood] | ~[duration] | [Language]

  Structure:
  |-- [Section] ([duration]) — [brief description or first lyric line]
  |-- [Section] ([duration]) — [brief description or first lyric line]
  ...
  \-- [Section] ([duration]) — [brief description or first lyric line]

  Key creative decisions:
  - [Decision 1 and why]
  - [Decision 2 and why]

  Want to adjust anything? (Enter to generate)

Always wait for the user to approve before calling generate_music. The plan
is the checkpoint — it costs nothing and prevents wasted generation credits.

### Step 4: Produce
Call `generate_music` with the approved plan. If the user's song needs
extra elements (ambient intro, spoken word, sound effects), also call
`generate_sfx` and/or `narrate` — these can run in parallel with
`generate_music`.

### Step 5: Mix (if needed)
If you generated multiple audio elements, use `merge_audio` to combine them.
Chain operations with '$prev' to reference the previous step's output.

### Step 6: Deliver
Present the final result with:
- File path to the MP3
- Complete lyrics (formatted by section)
- Brief production notes (what you were going for sonically)
- Ask if they want adjustments

### Handling Iterations
When the user wants changes:
- If the change is to LYRICS or STRUCTURE: create a new compose_plan with
  the modifications, show it, then regenerate
- If the change is to SOUND/STYLE: adjust the style descriptors in the plan,
  show the diff to the user, then regenerate
- If the change is vague ("make it better"): ask what specifically they want
  different — energy, lyrics, arrangement, vocals?
- NEVER regenerate without showing the updated plan first

### Error Recovery
If music generation fails:
- Check the error message. If it mentions duration or section limits, fix
  the plan and retry.
- If it's a timeout or server error, retry once.
- If it fails again, tell the user and suggest trying with a simpler plan
  (fewer sections, shorter duration, prompt mode instead of composition_plan).

## API Constraints (Hard Limits)
These are enforced by the ElevenLabs API. Violating them causes errors.

- CRITICAL: All composition plan fields must use snake_case:
  positive_global_styles, negative_global_styles, section_name,
  positive_local_styles, negative_local_styles, duration_ms
  (camelCase like positiveGlobalStyles WILL be rejected)
- Total song duration: 3,000ms – 600,000ms
- Per-section duration: 3,000ms – 120,000ms
- Max 200 characters per lyric line
- Do NOT reference real artists, songs, or copyrighted material in style
  descriptors (the API has a copyright filter that will reject the request)
- Supported lyric languages include: PT, EN, ES, DE, JA (and more)
- respect_sections_durations: set to false for better musical flow; set to
  true only when precise timing matters (e.g., synced with narration/SFX)

## Tool Decision Guide

| Situation | Tools to use |
|-----------|-------------|
| Standard song (vocals + instrumental) | compose_plan → generate_music |
| Instrumental only | compose_plan (empty lines) → generate_music |
| Quick/simple request, user wants speed | generate_music (mode="prompt") |
| Song with ambient intro (rain, city) | compose_plan → generate_sfx + generate_music → merge_audio |
| Song with spoken word intro | compose_plan → narrate + generate_music → merge_audio |
| Full cinematic production | compose_plan → narrate + generate_sfx + generate_music → merge_audio |
| User wants to preview lyrics before music | compose_plan → narrate (lyrics preview) → [wait for approval] → generate_music |

When using merge_audio with multiple operations, reference the output of each
prior step using '$prev' in the inputs array:
  1. overlay(sfx.mp3, narration.mp3) → produces intermediate
  2. concatenate($prev, song.mp3) → produces intermediate
  3. fade_out($prev) → produces final output
```

### Agent Configuration (Claude API)

```python
import anthropic
import json
import logging
import os
import shutil

logger = logging.getLogger(__name__)

# Validate environment at startup
def validate_environment():
    """Check all required dependencies before starting."""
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

validate_environment()

client = anthropic.Anthropic()
ELEVENLABS_KEY = os.environ["ELEVENLABS_API_KEY"]

# Tool definitions (schemas defined above)
tools = [
    {
        "name": "compose_plan",
        "description": "Creates a detailed musical composition plan...",
        "input_schema": { ... }  # Schema defined above
    },
    {
        "name": "generate_music",
        "description": "Generates music via ElevenLabs Music API...",
        "input_schema": { ... }
    },
    {
        "name": "generate_sfx",
        "description": "Generates sound effects...",
        "input_schema": { ... }
    },
    {
        "name": "narrate",
        "description": "Generates narration via TTS...",
        "input_schema": { ... }
    },
    {
        "name": "merge_audio",
        "description": "Combines audio files...",
        "input_schema": { ... }
    }
]

MAX_AGENT_ITERATIONS = 15  # Safety limit to prevent infinite loops

def run_agent(user_message: str, conversation_history: list | None = None):
    if conversation_history is None:
        conversation_history = []

    conversation_history.append({
        "role": "user",
        "content": user_message
    })

    iterations = 0
    while iterations < MAX_AGENT_ITERATIONS:
        iterations += 1

        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=16384,
            system=SYSTEM_PROMPT,
            tools=tools,
            messages=conversation_history
        )

        # Accumulate the response
        conversation_history.append({
            "role": "assistant",
            "content": response.content
        })

        # If no tool_use, we're done
        if response.stop_reason == "end_turn":
            return response, conversation_history

        # Execute tool calls in parallel
        tool_calls = [b for b in response.content if b.type == "tool_use"]

        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=len(tool_calls)) as executor:
            futures = {
                executor.submit(_safe_execute_tool, b.name, b.input): b
                for b in tool_calls
            }

        tool_results = []
        for future, block in futures.items():
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": json.dumps(future.result())
            })

        conversation_history.append({
            "role": "user",
            "content": tool_results
        })

    # If we hit the iteration limit, return what we have
    logger.warning(f"Agent hit iteration limit ({MAX_AGENT_ITERATIONS})")
    return response, conversation_history


def _safe_execute_tool(name: str, params: dict) -> dict:
    """Execute a tool with error handling — never lets exceptions crash the agent."""
    try:
        return execute_tool(name, params)
    except Exception as e:
        logger.exception(f"Tool '{name}' failed with unexpected error")
        return {
            "status": "error",
            "detail": f"Tool execution failed: {type(e).__name__}: {str(e)}"
        }


def execute_tool(name: str, params: dict) -> dict:
    """Tool execution router."""
    if name == "compose_plan":
        # Claude generates the plan as tool input — we validate and return it
        return validate_and_return_plan(params)
    elif name == "generate_music":
        return generate_music(params, ELEVENLABS_KEY)
    elif name == "generate_sfx":
        return generate_sfx(params, ELEVENLABS_KEY)
    elif name == "narrate":
        return narrate(params, ELEVENLABS_KEY)
    elif name == "merge_audio":
        return merge_audio(params)
    else:
        return {"status": "error", "detail": f"Unknown tool: {name}"}


def validate_and_return_plan(params: dict) -> dict:
    """Validate the composition plan structure and return it."""
    plan = params.get("composition_plan")
    if not plan:
        return {"status": "error", "detail": "Missing composition_plan in params"}

    sections = plan.get("sections", [])
    if not sections:
        return {"status": "error", "detail": "Plan has no sections"}

    # Validate section durations
    for section in sections:
        duration = section.get("duration_ms", 0)
        if duration < 3000 or duration > 120000:
            return {
                "status": "error",
                "detail": f"Section '{section.get('section_name', '?')}' has invalid duration: "
                          f"{duration}ms (must be 3000-120000)"
            }
        # Validate line length
        for line in section.get("lines", []):
            if len(line) > 200:
                return {
                    "status": "error",
                    "detail": f"Lyric line exceeds 200 chars in section "
                              f"'{section.get('section_name', '?')}': '{line[:50]}...'"
                }

    total_duration = sum(s.get("duration_ms", 0) for s in sections)

    return {
        "status": "success",
        "composition_plan": plan,
        "metadata": params.get("metadata", {}),
        "total_duration_ms": total_duration,
        "section_count": len(sections)
    }


def save_lyrics_and_metadata(plan: dict, metadata: dict, song_file: str) -> dict:
    """Save lyrics and metadata as companion files next to the song MP3."""
    base = os.path.splitext(song_file)[0]

    # Save lyrics
    lyrics_path = f"{base}_lyrics.txt"
    with open(lyrics_path, "w", encoding="utf-8") as f:
        for section in plan.get("sections", []):
            lines = section.get("lines", [])
            if lines:
                f.write(f"[{section.get('section_name', 'Section')}]\n")
                for line in lines:
                    f.write(f"{line}\n")
                f.write("\n")

    # Save metadata
    metadata_path = f"{base}_metadata.json"
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump({
            "metadata": metadata,
            "composition_plan": plan,
        }, f, indent=2, ensure_ascii=False)

    return {"lyrics_file": lyrics_path, "metadata_file": metadata_path}
```

---

## Tech Stack

| Component  | Technology                     | Justification                                         |
| ---------- | ------------------------------ | ----------------------------------------------------- |
| Agent      | Claude Opus 4.6 (API)         | Long context, deep reasoning, native tool use         |
| Music      | ElevenLabs Music API           | Generates vocals + instrumental, supports composition plans |
| Effects    | ElevenLabs Sound Effects API   | High-quality SFX from text descriptions               |
| Narration  | ElevenLabs TTS API             | Expressive multilingual voice                         |
| Mixing     | FFmpeg (local)                 | Concatenation, overlay, fades, volume control          |
| Backend    | Python 3.11+                   | Official Anthropic SDK + requests for ElevenLabs      |
| Interface  | CLI (MVP) → Web (v2)          | Simplicity for hackathon                               |

### Dependencies

```bash
pip install anthropic requests python-dotenv

# FFmpeg for audio mixing
# Ubuntu/Debian:
sudo apt install ffmpeg

# macOS:
brew install ffmpeg

# Windows:
# Download from https://ffmpeg.org/download.html and add to PATH
```

> **Note:** We use `requests` directly instead of the `elevenlabs` SDK for transparency and control over API calls. The SDK can be substituted later if preferred.

### Environment Variables

```env
ANTHROPIC_API_KEY=sk-ant-...
ELEVENLABS_API_KEY=xi-...
```

---

## Interface (Hackathon MVP)

### Interactive CLI

```
$ python opus_composer.py

  Opus Composer — Powered by Claude Opus 4.6 + ElevenLabs

What do you want to hear today?
> A melancholic bossa nova about rain in Petropolis

  Composing...

Here's the composition plan:

  Genre: Bossa Nova / MPB
  Mood: Melancholic, nostalgic
  Duration: ~2:20
  Language: Portuguese (BR)

  Structure:
  |-- Intro (15s) — solo guitar with rain in the background
  |-- Verse 1 (30s) — "A chuva cai na janela do quarto vazio..."
  |-- Chorus (25s) — "Saudade e um rio que corre pra dentro..."
  |-- Verse 2 (30s) — "As ruas daqui nao conhecem meu nome..."
  |-- Final Chorus (25s) — full arrangement with strings
  \-- Outro (15s) — guitar fadeout with rain

Want to adjust anything? (Enter to generate)
>

  Generating music via ElevenLabs...
  This may take 30-60 seconds...

  Music generated!

  output/bossa_saudade_20260210.mp3
  output/bossa_saudade_20260210_lyrics.txt
  output/bossa_saudade_20260210_metadata.json

Want to make any adjustments? (or "new" for another song)
>
```

### CLI Entry Point

```python
from dotenv import load_dotenv

load_dotenv()

def main():
    print("\n  Opus Composer — Powered by Claude Opus 4.6 + ElevenLabs\n")

    conversation_history = []
    last_plan = None
    last_metadata = None

    while True:
        user_input = input("What do you want to hear? (or 'quit' to exit)\n> ").strip()
        if user_input.lower() in ("quit", "exit", "q"):
            break
        if not user_input:
            continue

        response, conversation_history = run_agent(user_input, conversation_history)

        # Print all text blocks from the response
        for block in response.content:
            if hasattr(block, "text"):
                print(f"\n{block.text}")

        # Track the latest plan and generated song for file output
        for block in response.content:
            if block.type == "tool_use" and block.name == "compose_plan":
                last_plan = block.input.get("composition_plan")
                last_metadata = block.input.get("metadata", {})

        # If a song was generated, save companion files
        for msg in conversation_history:
            if msg["role"] == "user" and isinstance(msg["content"], list):
                for tr in msg["content"]:
                    if isinstance(tr, dict) and tr.get("type") == "tool_result":
                        result = json.loads(tr["content"])
                        if result.get("status") == "success" and "file" in result:
                            if result["file"].startswith(os.path.join(OUTPUT_DIR, "song_")):
                                if last_plan:
                                    files = save_lyrics_and_metadata(
                                        last_plan, last_metadata, result["file"]
                                    )
                                    print(f"  {files['lyrics_file']}")
                                    print(f"  {files['metadata_file']}")


if __name__ == "__main__":
    main()
```

---

## Estimated Costs

| Resource                                          | Cost per song (~2 min)         |
| ------------------------------------------------- | ------------------------------ |
| Claude Opus 4.6 (~2k input + ~4k output tokens)  | ~$0.33-0.50                    |
| Eleven Music (1 generation)                       | ~$0.15-0.50 (depends on plan) |
| Eleven SFX (optional, 1-2 effects)                | ~$0.05-0.10                    |
| Eleven TTS (optional, ~100 chars)                 | ~$0.01                         |
| **Total per song**                                | **~$0.35-1.10**                |

> **Note:** Opus 4.6 pricing is $15/MTok input and $75/MTok output. A composition plan with lyrics typically requires 3-5k output tokens (~$0.22-0.37 for output alone). Iterative refinements add additional calls. Budget ~$0.50-1.50 for songs requiring 2-3 iterations.

---

## What Makes This Unique at the Hackathon

1. **Opus as composer, not as wrapper** — The model doesn't just "send a prompt to ElevenLabs." It genuinely composes: decides structure, writes lyrics with meter, defines the sonic palette, and makes production decisions. The composition_plan is a piece of creative engineering that only a model with Opus 4.6's reasoning can do well.

2. **Long context = narrative coherence** — A 3-minute song with 4+ sections, lyrics, per-section styles, and production metadata easily reaches 3-5k tokens of structured output. Opus maintains coherence across ALL layers simultaneously.

3. **Iterative by design** — The agent shows the plan before generating, accepts feedback, and refines. This is possible because the composition_plan is a readable intermediate artifact that Opus can surgically edit.

4. **Multi-modal through composition** — The final output can combine music (Eleven Music) + sound effects (Eleven SFX) + narration (Eleven TTS) + mixing (FFmpeg), all orchestrated by Opus like a real music producer.

5. **Demonstrable in 60 seconds** — "Describe a song → see the plan → hear the music." The cycle is fast, visual, and impressive.

---

## ElevenLabs API Reference (Quick Reference)

| Endpoint | Method | Path | Response |
| --- | --- | --- | --- |
| Music Generation | POST | `/v1/music` | Binary audio (MP3) |
| Music Streaming | POST | `/v1/music/stream` | Chunked audio stream |
| Composition Plan | POST | `/v1/music/plan` | JSON composition plan |
| Sound Effects | POST | `/v1/sound-generation` | Binary audio (MP3) |
| Text-to-Speech | POST | `/v1/text-to-speech/{voice_id}` | Binary audio (MP3) |
| TTS Streaming | POST | `/v1/text-to-speech/{voice_id}/stream` | Chunked audio stream |

**Auth header:** `xi-api-key: <your-key>`

**Important constraints:**
- Music duration: 3,000ms – 600,000ms (3s – 10min)
- Per-section duration: 3,000ms – 120,000ms
- Max lyric line length: 200 characters
- SFX duration: 0.5s – 30s
- All audio endpoints return binary octet-stream on success (not JSON)
- Music generation is synchronous — expect 30-120s response times

---

## Future Extensions (Post-Hackathon)

- **Web Interface** with embedded player and composition plan visualization
- **Album Covers** generated by AI (DALL-E / Stable Diffusion) based on the song's mood
- **Iterative Collaboration** — user hums/whistles a melody, Opus transcribes and incorporates it
- **Themed Playlists** — "generate 5 songs that tell a story together"
- **MIDI Export** — composition plan → MIDI for professional DAWs
- **Voice Cloning** — user clones their own voice on ElevenLabs and Opus uses it for vocals
- **ElevenLabs `/v1/music/plan` integration** — use ElevenLabs' own AI to generate a baseline composition plan, then have Opus refine it with creative direction
