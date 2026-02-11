#! src/shell/ffmpeg.py
#
# FFmpeg-based audio operations: merge, overlay, fade, volume.
#
# ## Invariants
# - All operations produce files in OUTPUT_DIR
# - Temp files are cleaned up in a finally block
# - '$prev' in inputs references the output of the previous operation
#
# ## Design Decisions
# - Operations are chained sequentially; each produces an intermediate file
# - concat uses ffmpeg's concat demuxer (-f concat) for lossless joining
# - overlay uses amix with volume + adelay for mixing with offset control

import logging
import os
import subprocess
import time
import uuid

from src.shell.environment import OUTPUT_DIR

logger = logging.getLogger(__name__)


def _get_audio_duration_ms(filepath: str) -> float:
    """Get audio file duration in milliseconds using ffprobe."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "quiet",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            filepath,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    try:
        return float(result.stdout.strip()) * 1000
    except ValueError:
        raise RuntimeError(
            f"ffprobe returned non-numeric duration for {filepath}: {result.stdout!r}"
        )


def merge_audio(params: dict) -> dict:
    """Combine multiple audio files into a final track using FFmpeg.

    Supports sequential operations: concatenate, overlay, fade_in, fade_out, volume.
    Each operation produces an intermediate file; use '$prev' to reference it.
    """
    operations = params["operations"]
    output_format = params.get("output_format", "mp3")
    final_output = os.path.join(
        OUTPUT_DIR, f"final_{int(time.time())}_{uuid.uuid4().hex[:6]}.{output_format}"
    )

    prev_file = None
    temp_files = []

    try:
        for i, op in enumerate(operations):
            is_last = i == len(operations) - 1
            output_file = (
                final_output
                if is_last
                else os.path.join(
                    OUTPUT_DIR, f"_temp_{uuid.uuid4().hex[:8]}.{output_format}"
                )
            )
            if not is_last:
                temp_files.append(output_file)

            # Resolve '$prev' references
            inputs = [
                prev_file if inp == "$prev" else inp for inp in op["inputs"]
            ]

            if None in inputs:
                return {
                    "status": "error",
                    "detail": (
                        f"Operation {i} ({op['type']}) references '$prev' "
                        f"but there is no previous output"
                    ),
                }

            if op["type"] == "concatenate":
                filelist_path = os.path.join(
                    OUTPUT_DIR, f"_filelist_{uuid.uuid4().hex[:8]}.txt"
                )
                temp_files.append(filelist_path)
                with open(filelist_path, "w", encoding="utf-8") as f:
                    for inp in inputs:
                        f.write(f"file '{os.path.abspath(inp)}'\n")
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
                        "-i", filelist_path, "-c", "copy", output_file,
                    ],
                    check=True,
                    capture_output=True,
                )

            elif op["type"] == "overlay":
                volume = op.get("params", {}).get("volume", 0.3)
                delay_ms = op.get("params", {}).get("delay_ms", 0)
                subprocess.run(
                    [
                        "ffmpeg", "-y",
                        "-i", inputs[0],
                        "-i", inputs[1],
                        "-filter_complex",
                        f"[1:a]volume={volume},adelay={delay_ms}|{delay_ms}[bg];"
                        f"[0:a][bg]amix=inputs=2:duration=longest",
                        output_file,
                    ],
                    check=True,
                    capture_output=True,
                )

            elif op["type"] == "fade_in":
                duration_ms = op.get("params", {}).get("duration_ms", 3000)
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-i", inputs[0],
                        "-af", f"afade=t=in:st=0:d={duration_ms / 1000}",
                        output_file,
                    ],
                    check=True,
                    capture_output=True,
                )

            elif op["type"] == "fade_out":
                duration_ms = op.get("params", {}).get("duration_ms", 3000)
                total_duration_ms = _get_audio_duration_ms(inputs[0])
                fade_start_s = (total_duration_ms - duration_ms) / 1000
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-i", inputs[0],
                        "-af", f"afade=t=out:st={fade_start_s}:d={duration_ms / 1000}",
                        output_file,
                    ],
                    check=True,
                    capture_output=True,
                )

            elif op["type"] == "volume":
                volume = op.get("params", {}).get("volume", 1.0)
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-i", inputs[0],
                        "-af", f"volume={volume}",
                        output_file,
                    ],
                    check=True,
                    capture_output=True,
                )

            prev_file = output_file

        return {"status": "success", "file": final_output}

    except subprocess.CalledProcessError as e:
        stderr_text = (
            e.stderr.decode() if isinstance(e.stderr, bytes)
            else e.stderr or "unknown error"
        )[:500]
        logger.error(f"FFmpeg operation failed: {stderr_text}")
        return {"status": "error", "detail": f"FFmpeg failed: {stderr_text}"}
    finally:
        for tf in temp_files:
            try:
                os.remove(tf)
            except OSError as e:
                logger.debug(f"Failed to remove temp file {tf}: {e}")
