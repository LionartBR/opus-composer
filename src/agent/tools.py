#! src/agent/tools.py
#
# Tool schema definitions for the Opus Composer agent.
# These are passed to Claude's API as the `tools` parameter.
#
# ## Design Decisions
# - All field names use snake_case to match ElevenLabs API requirements
# - compose_plan uses "structured output via tool use" pattern: Claude
#   generates the plan as tool input, the handler validates and returns it
# - critique_plan does real computation: the handler runs programmatic rubric
#   checks and returns objective findings (unlike compose_plan's passthrough)

TOOLS = [
    {
        "name": "compose_plan",
        "description": (
            "Creates a detailed musical composition plan from a natural language "
            "description. The plan includes section structure, lyrics, "
            "positive/negative styles, and durations. Returns a JSON compatible "
            "with the ElevenLabs Music API. IMPORTANT: Use snake_case for all "
            "field names (positive_global_styles, not positiveGlobalStyles)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "user_request": {
                    "type": "string",
                    "description": "The user's description of the desired song, in any language",
                },
                "composition_plan": {
                    "type": "object",
                    "description": "The structured composition plan compatible with ElevenLabs Music API",
                    "properties": {
                        "positive_global_styles": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Global positive style descriptors (genre, instruments, mood)",
                        },
                        "negative_global_styles": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Global negative style descriptors (what to avoid)",
                        },
                        "sections": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "section_name": {
                                        "type": "string",
                                        "description": "Name of the section (1-100 chars). E.g., 'Intro', 'Verse 1', 'Chorus'",
                                        "maxLength": 100,
                                    },
                                    "positive_local_styles": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                        "description": "Section-specific positive style descriptors",
                                    },
                                    "negative_local_styles": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                        "description": "Section-specific negative style descriptors",
                                    },
                                    "duration_ms": {
                                        "type": "integer",
                                        "description": "Section duration in milliseconds (3000-120000)",
                                        "minimum": 3000,
                                        "maximum": 120000,
                                    },
                                    "lines": {
                                        "type": "array",
                                        "items": {"type": "string", "maxLength": 200},
                                        "description": "Lyrics for this section. Empty array for instrumental sections. Max 200 chars per line.",
                                    },
                                },
                                "required": ["section_name", "duration_ms"],
                            },
                        },
                    },
                    "required": ["positive_global_styles", "sections"],
                },
                "metadata": {
                    "type": "object",
                    "description": "Human-readable metadata about the composition (not sent to ElevenLabs)",
                    "properties": {
                        "genre": {"type": "string"},
                        "mood": {"type": "string"},
                        "bpm_suggestion": {"type": "string"},
                        "key_suggestion": {"type": "string"},
                        "vocal_style": {"type": "string"},
                        "total_duration_ms": {"type": "integer"},
                        "language": {"type": "string"},
                    },
                },
            },
            "required": ["user_request", "composition_plan"],
        },
    },
    {
        "name": "critique_plan",
        "description": (
            "Evaluates a composition plan against quality rubrics. Call this "
            "AFTER compose_plan to check for issues before presenting to the "
            "user. The handler runs programmatic checks and returns findings. "
            "If issues are found, revise with a new compose_plan call."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "composition_plan": {
                    "type": "object",
                    "description": "The composition plan to critique",
                },
                "metadata": {
                    "type": "object",
                    "description": "Plan metadata (genre, mood, etc.)",
                },
            },
            "required": ["composition_plan"],
        },
    },
    {
        "name": "generate_music",
        "description": (
            "Generates a complete song (vocals + instrumental) using the "
            "ElevenLabs Music API from a composition_plan or direct prompt. "
            "Returns audio as MP3. The API call may take 30-120 seconds."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": ["composition_plan", "prompt"],
                    "description": "Generation mode: 'composition_plan' for granular control, 'prompt' for quick generation. These are mutually exclusive.",
                },
                "composition_plan": {
                    "type": "object",
                    "description": "The complete composition plan (when mode='composition_plan'). Must use snake_case field names.",
                },
                "prompt": {
                    "type": "string",
                    "description": "Direct text prompt (when mode='prompt')",
                },
                "music_length_ms": {
                    "type": "integer",
                    "description": "Duration in ms (3000-600000). Only used with mode='prompt'",
                    "minimum": 3000,
                    "maximum": 600000,
                },
                "force_instrumental": {
                    "type": "boolean",
                    "description": "Force instrumental-only generation (only with mode='prompt')",
                    "default": False,
                },
                "respect_sections_durations": {
                    "type": "boolean",
                    "description": "If true, strictly respects section durations from the plan. If false, allows the model to adjust for better musical quality. API default is true.",
                    "default": True,
                },
            },
            "required": ["mode"],
        },
    },
    {
        "name": "generate_sfx",
        "description": (
            "Generates sound effects from text descriptions via ElevenLabs. "
            "Useful for ambient intros (rain, city), transitions, or special "
            "effects that complement the music."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "description": {
                    "type": "string",
                    "description": "Text description of the desired sound effect",
                },
                "duration_seconds": {
                    "type": "number",
                    "description": "Duration in seconds (0.5-30). Auto-detected if omitted.",
                    "minimum": 0.5,
                    "maximum": 30,
                },
                "loop": {
                    "type": "boolean",
                    "description": "If true, creates a seamless loop. Requires eleven_text_to_sound_v2 model.",
                    "default": False,
                },
                "prompt_influence": {
                    "type": "number",
                    "description": "How closely the model follows the prompt (0.0-1.0). Higher = more literal.",
                    "default": 0.3,
                    "minimum": 0.0,
                    "maximum": 1.0,
                },
            },
            "required": ["description"],
        },
    },
    {
        "name": "narrate",
        "description": (
            "Generates spoken voice audio via ElevenLabs TTS. Useful for "
            "narrated intros, spoken word, lyric previews, or interludes."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {
                    "type": "string",
                    "description": "Text to be narrated",
                },
                "voice_id": {
                    "type": "string",
                    "description": "ElevenLabs voice ID. Default: Rachel (21m00Tcm4TlvDq8ikWAM)",
                    "default": "21m00Tcm4TlvDq8ikWAM",
                },
                "model_id": {
                    "type": "string",
                    "description": "TTS model to use",
                    "default": "eleven_multilingual_v2",
                },
                "voice_settings": {
                    "type": "object",
                    "properties": {
                        "stability": {"type": "number", "minimum": 0, "maximum": 1, "default": 0.5},
                        "similarity_boost": {"type": "number", "minimum": 0, "maximum": 1, "default": 0.75},
                        "style": {"type": "number", "minimum": 0, "maximum": 1, "default": 0.0},
                        "speed": {"type": "number", "minimum": 0.25, "maximum": 4.0, "default": 1.0},
                    },
                },
                "language_code": {
                    "type": "string",
                    "description": "ISO 639-1 language code to enforce (e.g., 'pt', 'en', 'es')",
                },
            },
            "required": ["text"],
        },
    },
    {
        "name": "merge_audio",
        "description": (
            "Combines multiple audio files into a final track using FFmpeg. "
            "Supports sequential concatenation and overlay mixing with volume "
            "control. Operations are chained — each produces an intermediate "
            "file fed to the next."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "operations": {
                    "type": "array",
                    "description": (
                        "List of audio operations to execute in sequence. Each "
                        "operation produces a file that can be referenced as "
                        "'$prev' in subsequent operations."
                    ),
                    "items": {
                        "type": "object",
                        "properties": {
                            "type": {
                                "type": "string",
                                "enum": ["concatenate", "overlay", "fade_in", "fade_out", "volume"],
                                "description": "Operation type",
                            },
                            "inputs": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Input file paths. Use '$prev' to reference the output of the previous operation.",
                            },
                            "params": {
                                "type": "object",
                                "description": "Operation-specific parameters: volume (0.0-2.0), delay_ms (int), duration_ms (int)",
                            },
                        },
                        "required": ["type", "inputs"],
                    },
                },
                "output_format": {
                    "type": "string",
                    "enum": ["mp3", "wav", "flac"],
                    "default": "mp3",
                },
            },
            "required": ["operations"],
        },
    },
]
