#! src/core/critique.py
#
# Pure critique logic: rubric checks for composition plan quality.
#
# ## Invariants
# - All functions are pure: no IO, no network, no async
# - Returns dicts with "passed" key (not exceptions)
# - Syllable counting delegated to src/core/syllables.py
#
# ## Design Decisions
# - Energy arc uses composite score (section name + duration + style keywords)
#   not just section names, for better accuracy.
# - Vague term blocklist is hardcoded, not configurable — simpler,
#   and these terms are universally unhelpful for music generation.
# - count_syllables re-exported here to keep critique as the public API
#   while syllables.py handles language-specific heuristics.

from src.core.syllables import count_syllables  # noqa: F401 — re-exported

# ---------------------------------------------------------------------------
# Vague style blocklist — terms that give no actionable sonic information
# ---------------------------------------------------------------------------

VAGUE_TERMS = frozenset({
    "beautiful", "professional", "good", "nice", "amazing",
    "cool", "awesome", "epic", "perfect", "quality",
    "polished", "modern", "fresh",
})

# ---------------------------------------------------------------------------
# Genre → duration range (ms)
# ---------------------------------------------------------------------------

GENRE_DURATION_RANGES = {
    "pop": (120_000, 240_000),
    "rock": (150_000, 300_000),
    "hip-hop": (120_000, 270_000),
    "hip hop": (120_000, 270_000),
    "rap": (120_000, 270_000),
    "ballad": (180_000, 360_000),
    "electronic": (180_000, 480_000),
    "edm": (180_000, 480_000),
    "bossa nova": (150_000, 300_000),
    "mpb": (150_000, 300_000),
    "punk": (90_000, 180_000),
    "jazz": (240_000, 600_000),
}

DEFAULT_DURATION_RANGE = (90_000, 360_000)

# ---------------------------------------------------------------------------
# Energy scoring tables
# ---------------------------------------------------------------------------

_SECTION_NAME_ENERGY = {
    "intro": 1, "outro": 1,
    "verse": 3,
    "pre-chorus": 4, "pre chorus": 4, "prechorus": 4, "bridge": 4,
    "chorus": 5,
}

_HIGH_ENERGY_KEYWORDS = frozenset({"drums", "loud", "intense", "heavy"})
_LOW_ENERGY_KEYWORDS = frozenset({"quiet", "sparse", "minimal", "soft"})


# ===== Rubric checks =====


def check_metric_consistency(sections: list, lang: str = "en") -> dict:
    """Check syllable count variance within each section.

    Lines in the same section should have syllable counts within ±3 of each
    other. Instrumental sections (no lines) and single-line sections pass.
    """
    issues = []

    for section in sections:
        lines = section.get("lines") or []
        if len(lines) <= 1:
            continue

        counts = [count_syllables(line, lang) for line in lines]
        variance = max(counts) - min(counts)
        if variance > 3:
            name = section.get("section_name", "?")
            issues.append(
                f"'{name}' has inconsistent meter: syllable counts range "
                f"from {min(counts)} to {max(counts)} (variance {variance}, max allowed 3)"
            )

    return {"passed": len(issues) == 0, "issues": issues}


def check_energy_arc(sections: list) -> dict:
    """Check that the song has both a rise AND fall in energy.

    Scores each section using name keywords, duration, and local style
    keywords. Requires ≥3 sections to evaluate; fewer sections pass.
    """
    if len(sections) < 3:
        return {"passed": True, "issues": []}

    scores = []
    for section in sections:
        score = _compute_energy_score(section)
        scores.append(score)

    # Check for rise: some section has higher energy than a preceding one
    has_rise = any(scores[i] > scores[i - 1] for i in range(1, len(scores)))
    # Check for fall: some section has lower energy than a preceding one
    has_fall = any(scores[i] < scores[i - 1] for i in range(1, len(scores)))

    issues = []
    if not has_rise and not has_fall:
        issues.append(
            "Energy arc is flat — all sections have similar energy. "
            "Add dynamic contrast (e.g., quieter verses, louder choruses)."
        )
    elif has_rise and not has_fall:
        issues.append(
            "Energy only rises, never falls — the song needs release/resolution. "
            "Consider a quieter bridge or stripped-down outro."
        )
    elif has_fall and not has_rise:
        issues.append(
            "Energy only falls, never rises — the song needs a build/climax. "
            "Consider building into the chorus with fuller instrumentation."
        )

    return {"passed": has_rise and has_fall, "issues": issues}


def _compute_energy_score(section: dict) -> int:
    """Compute a 1-10 energy score for a section."""
    score = 2  # baseline

    # Section name contribution
    name = section.get("section_name", "").lower()
    for keyword, energy in _SECTION_NAME_ENERGY.items():
        if keyword in name:
            score = energy
            break

    # Duration contribution
    duration = section.get("duration_ms", 0)
    if duration > 40000:
        score += 1
    elif duration < 15000:
        score -= 1

    # Local style keywords
    local_styles = " ".join(
        section.get("positive_local_styles", [])
    ).lower()
    if any(kw in local_styles for kw in _HIGH_ENERGY_KEYWORDS):
        score += 1
    if any(kw in local_styles for kw in _LOW_ENERGY_KEYWORDS):
        score -= 1

    return max(1, min(10, score))


def check_style_specificity(plan: dict) -> dict:
    """Reject vague style descriptors across all style arrays.

    Scans positive/negative global and local styles for terms from the
    blocklist. Case-insensitive word matching.
    """
    issues = []

    def _scan(styles: list, location: str):
        for style in styles:
            words = set(style.lower().split())
            found = words & VAGUE_TERMS
            if found:
                for term in sorted(found):
                    issues.append(
                        f"Vague term '{term}' in {location}: "
                        f"replace with specific sonic descriptors"
                    )

    _scan(plan.get("positive_global_styles", []), "positive_global_styles")
    _scan(plan.get("negative_global_styles", []), "negative_global_styles")

    for section in plan.get("sections", []):
        name = section.get("section_name", "?")
        _scan(section.get("positive_local_styles", []), f"'{name}' positive_local_styles")
        _scan(section.get("negative_local_styles", []), f"'{name}' negative_local_styles")

    return {"passed": len(issues) == 0, "issues": issues}


def check_negative_positive_contrast(plan: dict) -> dict:
    """Check that negatives exist, have ≥2 terms, and don't overlap positives.

    Compares global positive and negative style arrays. Case-insensitive
    word-level comparison.
    """
    positives = plan.get("positive_global_styles", [])
    negatives = plan.get("negative_global_styles", []) or []
    issues = []

    if len(negatives) < 2:
        issues.append(
            f"Only {len(negatives)} negative style(s) — use at least 2 to "
            f"clearly define what the song should NOT sound like"
        )

    # Check word-level overlap
    pos_words = set()
    for style in positives:
        pos_words.update(style.lower().split())

    neg_words = set()
    for style in negatives:
        neg_words.update(style.lower().split())

    overlap = pos_words & neg_words
    if overlap:
        issues.append(
            f"Overlap between positive and negative styles: {sorted(overlap)}. "
            f"Negatives should contrast positives, not repeat them."
        )

    return {"passed": len(issues) == 0, "issues": issues}


def _is_chorus_section(name: str) -> bool:
    """Check if a section name refers to a chorus (not pre-chorus/prechorus)."""
    lower = name.lower()
    if "chorus" not in lower:
        return False
    # Exclude pre-chorus variants
    for prefix in ("pre-chorus", "pre chorus", "prechorus"):
        if prefix in lower:
            return False
    return True


def check_chorus_memorability(sections: list) -> dict:
    """Check chorus quality: line count, length, and repetition.

    Finds sections with 'chorus' in the name. If no chorus exists, passes.
    Checks: 2-6 lines, avg line 20-80 chars, some repeated words.
    """
    choruses = [
        s for s in sections
        if _is_chorus_section(s.get("section_name", ""))
    ]

    if not choruses:
        return {"passed": True, "issues": []}

    issues = []
    for chorus in choruses:
        name = chorus.get("section_name", "Chorus")
        lines = chorus.get("lines") or []

        # Line count check
        if len(lines) < 2:
            issues.append(f"'{name}' has only {len(lines)} line(s) — choruses need 2-6 lines")
            continue
        if len(lines) > 6:
            issues.append(f"'{name}' has {len(lines)} lines — choruses should be 2-6 lines for memorability")
            continue

        # Average line length
        avg_len = sum(len(line) for line in lines) / len(lines)
        if avg_len < 20:
            issues.append(f"'{name}' lines are too short (avg {avg_len:.0f} chars) — add substance")
        elif avg_len > 80:
            issues.append(f"'{name}' lines are too long (avg {avg_len:.0f} chars) — shorter lines are more memorable")

        # Repetition check: at least some shared words across lines
        if len(lines) >= 2:
            all_words = []
            for line in lines:
                all_words.extend(line.lower().split())
            unique_words = set(all_words)
            if len(all_words) > 0:
                repetition_ratio = 1 - (len(unique_words) / len(all_words))
                if repetition_ratio < 0.1:
                    issues.append(
                        f"'{name}' lacks repetition — memorable choruses repeat key words/phrases"
                    )

    return {"passed": len(issues) == 0, "issues": issues}


def check_duration_sanity(plan: dict, metadata: dict) -> dict:
    """Check total duration fits genre range; flag unusual section durations.

    Uses genre-specific ranges from GENRE_DURATION_RANGES.
    Unknown genres use DEFAULT_DURATION_RANGE.
    """
    sections = plan.get("sections", [])
    total_ms = sum(s.get("duration_ms", 0) for s in sections)

    genre = (metadata or {}).get("genre", "").lower().strip()
    min_ms, max_ms = DEFAULT_DURATION_RANGE

    for key, (lo, hi) in GENRE_DURATION_RANGES.items():
        if key in genre:
            min_ms, max_ms = lo, hi
            break

    issues = []

    if total_ms < min_ms:
        issues.append(
            f"Total duration {total_ms}ms is below typical range for "
            f"genre ({min_ms}-{max_ms}ms)"
        )
    elif total_ms > max_ms:
        issues.append(
            f"Total duration {total_ms}ms exceeds typical range for "
            f"genre ({min_ms}-{max_ms}ms)"
        )

    # Flag unusual individual section durations
    for section in sections:
        name = section.get("section_name", "").lower()
        duration = section.get("duration_ms", 0)

        if "intro" in name and duration > 25000:
            issues.append(
                f"Intro is {duration}ms — consider shortening to ≤25s "
                f"to keep listener engagement"
            )
        if "verse" in name and duration < 15000:
            issues.append(
                f"'{section.get('section_name', '?')}' is only {duration}ms — "
                f"verses typically need ≥15s for lyric delivery"
            )

    passed = total_ms >= min_ms and total_ms <= max_ms
    return {"passed": passed, "issues": issues}


# ===== Aggregator =====


def evaluate_plan(params: dict) -> dict:
    """Run all critique checks and return structured results.

    Params should contain 'composition_plan' and optionally 'metadata'.
    Returns {"overall_passed": bool, "checks": [{"name": ..., "passed": ..., "issues": ...}]}
    """
    plan = params.get("composition_plan") or {}
    metadata = params.get("metadata") or {}
    sections = plan.get("sections", [])
    lang = metadata.get("language", "en") or "en"

    checks = [
        {
            "name": "metric_consistency",
            **check_metric_consistency(sections, lang),
        },
        {
            "name": "energy_arc",
            **check_energy_arc(sections),
        },
        {
            "name": "style_specificity",
            **check_style_specificity(plan),
        },
        {
            "name": "negative_positive_contrast",
            **check_negative_positive_contrast(plan),
        },
        {
            "name": "chorus_memorability",
            **check_chorus_memorability(sections),
        },
        {
            "name": "duration_sanity",
            **check_duration_sanity(plan, metadata),
        },
    ]

    overall = all(c["passed"] for c in checks)

    return {
        "status": "success",
        "overall_passed": overall,
        "checks": checks,
    }
