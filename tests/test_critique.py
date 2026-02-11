#! tests/test_critique.py
#
# Tests for pure critique logic: rubric checks for composition plan quality.
# TDD: these tests are written BEFORE the implementation.

from src.core.critique import (
    check_chorus_memorability,
    check_duration_sanity,
    check_energy_arc,
    check_metric_consistency,
    check_negative_positive_contrast,
    check_style_specificity,
    count_syllables,
    evaluate_plan,
)


def _make_plan(
    sections=None,
    positive_global_styles=None,
    negative_global_styles=None,
    metadata=None,
):
    """Helper: build a minimal valid composition plan params dict for critique."""
    if sections is None:
        sections = [
            {
                "section_name": "Verse 1",
                "duration_ms": 30000,
                "lines": ["First line of the verse", "Second line of the verse"],
                "positive_local_styles": ["acoustic guitar", "warm"],
                "negative_local_styles": ["distorted", "loud"],
            }
        ]
    plan = {
        "positive_global_styles": positive_global_styles or ["pop", "piano"],
        "sections": sections,
    }
    if negative_global_styles is not None:
        plan["negative_global_styles"] = negative_global_styles
    return {
        "composition_plan": plan,
        "metadata": metadata or {"genre": "Pop", "mood": "Happy"},
    }


# ---------------------------------------------------------------------------
# count_syllables — English
# ---------------------------------------------------------------------------


def test_syllables_en_simple_word():
    assert count_syllables("hello", "en") == 2


def test_syllables_en_monosyllable():
    assert count_syllables("cat", "en") == 1


def test_syllables_en_silent_e():
    assert count_syllables("cake", "en") == 1


def test_syllables_en_multisyllable():
    assert count_syllables("beautiful", "en") == 3


def test_syllables_en_multiword():
    assert count_syllables("hello world", "en") == 3


def test_syllables_en_empty():
    assert count_syllables("", "en") == 0


def test_syllables_en_the():
    assert count_syllables("the", "en") == 1


def test_syllables_en_fire():
    # "fire" is commonly 1-2 syllables; heuristic should get >= 1
    result = count_syllables("fire", "en")
    assert result >= 1


# ---------------------------------------------------------------------------
# count_syllables — Portuguese
# ---------------------------------------------------------------------------


def test_syllables_pt_simple():
    assert count_syllables("casa", "pt") == 2


def test_syllables_pt_nasal():
    # "coração" = co-ra-ção = 3
    assert count_syllables("coração", "pt") == 3


def test_syllables_pt_diphthong():
    # "pai" has diphthong "ai" = 1 syllable
    assert count_syllables("pai", "pt") == 1


def test_syllables_pt_multiword():
    # "eu te amo" = eu(1) te(1) a-mo(2) = 4
    assert count_syllables("eu te amo", "pt") == 4


def test_syllables_pt_empty():
    assert count_syllables("", "pt") == 0


def test_syllables_pt_accented():
    # "café" = ca-fé = 2
    assert count_syllables("café", "pt") == 2


# ---------------------------------------------------------------------------
# count_syllables — Spanish
# ---------------------------------------------------------------------------


def test_syllables_es_simple():
    assert count_syllables("casa", "es") == 2


def test_syllables_es_diphthong():
    # "cielo" = cie-lo = 2 (ie is a diphthong)
    assert count_syllables("cielo", "es") == 2


def test_syllables_es_multiword():
    # "yo te quiero" = yo(1) te(1) quie-ro(2) = 4
    assert count_syllables("yo te quiero", "es") == 4


def test_syllables_es_empty():
    assert count_syllables("", "es") == 0


def test_syllables_es_accented():
    # "canción" = can-ción = 2
    assert count_syllables("canción", "es") == 2


# ---------------------------------------------------------------------------
# count_syllables — unknown language defaults to English
# ---------------------------------------------------------------------------


def test_syllables_unknown_lang_defaults():
    # Unknown lang should still work (defaults to EN rules)
    result = count_syllables("hello", "xx")
    assert result == 2


# ---------------------------------------------------------------------------
# check_metric_consistency
# ---------------------------------------------------------------------------


def test_metric_consistency_low_variance_passes():
    sections = [
        {
            "section_name": "Verse 1",
            "duration_ms": 30000,
            "lines": [
                "I walk along the road today",  # ~8 syllables
                "The sun is shining on my way",  # ~8 syllables
                "I feel the wind upon my face",  # ~8 syllables
            ],
        }
    ]
    result = check_metric_consistency(sections, "en")
    assert result["passed"] is True


def test_metric_consistency_high_variance_fails():
    sections = [
        {
            "section_name": "Verse 1",
            "duration_ms": 30000,
            "lines": [
                "Hi",  # 1 syllable
                "I walk along the winding road beneath the starry sky tonight",  # many
            ],
        }
    ]
    result = check_metric_consistency(sections, "en")
    assert result["passed"] is False
    assert len(result["issues"]) > 0


def test_metric_consistency_instrumental_section_passes():
    sections = [
        {
            "section_name": "Intro",
            "duration_ms": 10000,
            "lines": [],
        }
    ]
    result = check_metric_consistency(sections, "en")
    assert result["passed"] is True


def test_metric_consistency_single_line_passes():
    sections = [
        {
            "section_name": "Bridge",
            "duration_ms": 15000,
            "lines": ["Just one lonely line"],
        }
    ]
    result = check_metric_consistency(sections, "en")
    assert result["passed"] is True


def test_metric_consistency_multiple_sections():
    sections = [
        {
            "section_name": "Verse 1",
            "duration_ms": 30000,
            "lines": [
                "Short line here",
                "Another short one",
            ],
        },
        {
            "section_name": "Verse 2",
            "duration_ms": 30000,
            "lines": [
                "Hi",
                "I walk along the winding road beneath the starry moonlit sky tonight",
            ],
        },
    ]
    result = check_metric_consistency(sections, "en")
    assert result["passed"] is False
    # The issue should mention Verse 2
    assert any("Verse 2" in issue for issue in result["issues"])


# ---------------------------------------------------------------------------
# check_energy_arc
# ---------------------------------------------------------------------------


def test_energy_arc_rise_and_fall_passes():
    sections = [
        {"section_name": "Intro", "duration_ms": 10000, "positive_local_styles": ["sparse", "quiet"]},
        {"section_name": "Verse", "duration_ms": 30000, "positive_local_styles": ["acoustic"]},
        {"section_name": "Chorus", "duration_ms": 25000, "positive_local_styles": ["drums", "loud"]},
        {"section_name": "Outro", "duration_ms": 10000, "positive_local_styles": ["sparse", "soft"]},
    ]
    result = check_energy_arc(sections)
    assert result["passed"] is True


def test_energy_arc_flat_fails():
    sections = [
        {"section_name": "Part 1", "duration_ms": 30000, "positive_local_styles": ["acoustic"]},
        {"section_name": "Part 2", "duration_ms": 30000, "positive_local_styles": ["acoustic"]},
        {"section_name": "Part 3", "duration_ms": 30000, "positive_local_styles": ["acoustic"]},
    ]
    result = check_energy_arc(sections)
    assert result["passed"] is False


def test_energy_arc_monotonic_rise_fails():
    sections = [
        {"section_name": "Intro", "duration_ms": 10000, "positive_local_styles": ["quiet"]},
        {"section_name": "Verse", "duration_ms": 30000, "positive_local_styles": ["moderate"]},
        {"section_name": "Chorus", "duration_ms": 25000, "positive_local_styles": ["loud", "drums"]},
    ]
    result = check_energy_arc(sections)
    assert result["passed"] is False
    assert any("fall" in issue.lower() or "release" in issue.lower() for issue in result["issues"])


def test_energy_arc_section_name_keywords():
    # Section names alone should contribute to energy scoring
    sections = [
        {"section_name": "Intro", "duration_ms": 10000},
        {"section_name": "Verse 1", "duration_ms": 30000},
        {"section_name": "Chorus", "duration_ms": 25000},
        {"section_name": "Outro", "duration_ms": 10000},
    ]
    result = check_energy_arc(sections)
    assert result["passed"] is True


def test_energy_arc_single_section_passes():
    # Can't evaluate arc with < 3 sections, should pass
    sections = [
        {"section_name": "Verse 1", "duration_ms": 30000},
    ]
    result = check_energy_arc(sections)
    assert result["passed"] is True


def test_energy_arc_two_sections_passes():
    sections = [
        {"section_name": "Verse 1", "duration_ms": 30000},
        {"section_name": "Chorus", "duration_ms": 25000},
    ]
    result = check_energy_arc(sections)
    assert result["passed"] is True


# ---------------------------------------------------------------------------
# check_style_specificity
# ---------------------------------------------------------------------------


def test_style_specificity_concrete_terms_pass():
    plan = {
        "positive_global_styles": ["solo grand piano", "reverb", "legato phrasing"],
        "negative_global_styles": ["distorted guitar", "heavy drums"],
        "sections": [
            {
                "section_name": "Verse",
                "positive_local_styles": ["fingerpicked acoustic guitar"],
                "negative_local_styles": ["electronic beats"],
            }
        ],
    }
    result = check_style_specificity(plan)
    assert result["passed"] is True


def test_style_specificity_vague_global_positive_fails():
    plan = {
        "positive_global_styles": ["beautiful", "professional"],
        "sections": [],
    }
    result = check_style_specificity(plan)
    assert result["passed"] is False
    assert any("beautiful" in issue.lower() for issue in result["issues"])


def test_style_specificity_vague_global_negative_fails():
    plan = {
        "positive_global_styles": ["piano", "acoustic"],
        "negative_global_styles": ["nice", "cool"],
        "sections": [],
    }
    result = check_style_specificity(plan)
    assert result["passed"] is False


def test_style_specificity_vague_local_styles_fail():
    plan = {
        "positive_global_styles": ["piano", "acoustic"],
        "sections": [
            {
                "section_name": "Verse",
                "positive_local_styles": ["amazing vibe"],
                "negative_local_styles": ["epic sound"],
            }
        ],
    }
    result = check_style_specificity(plan)
    assert result["passed"] is False


def test_style_specificity_no_styles_passes():
    # Plan with no style arrays at all should pass (nothing vague)
    plan = {
        "positive_global_styles": [],
        "sections": [],
    }
    result = check_style_specificity(plan)
    assert result["passed"] is True


def test_style_specificity_case_insensitive():
    plan = {
        "positive_global_styles": ["Beautiful Music", "PROFESSIONAL"],
        "sections": [],
    }
    result = check_style_specificity(plan)
    assert result["passed"] is False


# ---------------------------------------------------------------------------
# check_negative_positive_contrast
# ---------------------------------------------------------------------------


def test_contrast_good_negatives_pass():
    plan = {
        "positive_global_styles": ["acoustic guitar", "warm vocals", "intimate"],
        "negative_global_styles": ["distorted", "loud", "electronic", "heavy drums"],
        "sections": [],
    }
    result = check_negative_positive_contrast(plan)
    assert result["passed"] is True


def test_contrast_empty_negatives_fail():
    plan = {
        "positive_global_styles": ["pop", "piano"],
        "negative_global_styles": [],
        "sections": [],
    }
    result = check_negative_positive_contrast(plan)
    assert result["passed"] is False


def test_contrast_missing_negatives_fail():
    plan = {
        "positive_global_styles": ["pop", "piano"],
        "sections": [],
    }
    result = check_negative_positive_contrast(plan)
    assert result["passed"] is False


def test_contrast_overlapping_terms_fail():
    plan = {
        "positive_global_styles": ["piano", "acoustic", "warm"],
        "negative_global_styles": ["piano", "distorted"],
        "sections": [],
    }
    result = check_negative_positive_contrast(plan)
    assert result["passed"] is False
    assert any("overlap" in issue.lower() for issue in result["issues"])


def test_contrast_only_one_negative_fails():
    plan = {
        "positive_global_styles": ["pop", "piano"],
        "negative_global_styles": ["loud"],
        "sections": [],
    }
    result = check_negative_positive_contrast(plan)
    assert result["passed"] is False


def test_contrast_case_insensitive_overlap():
    plan = {
        "positive_global_styles": ["Piano", "Acoustic"],
        "negative_global_styles": ["piano", "distorted", "heavy"],
        "sections": [],
    }
    result = check_negative_positive_contrast(plan)
    assert result["passed"] is False


# ---------------------------------------------------------------------------
# check_chorus_memorability
# ---------------------------------------------------------------------------


def test_chorus_good_structure_passes():
    sections = [
        {
            "section_name": "Chorus",
            "duration_ms": 25000,
            "lines": [
                "We are the champions my friend",
                "And we'll keep on fighting",
                "We are the champions",
                "We are the champions of the world",
            ],
        }
    ]
    result = check_chorus_memorability(sections)
    assert result["passed"] is True


def test_chorus_too_few_lines_fails():
    sections = [
        {
            "section_name": "Chorus",
            "duration_ms": 25000,
            "lines": ["Only one line"],
        }
    ]
    result = check_chorus_memorability(sections)
    assert result["passed"] is False


def test_chorus_too_many_lines_fails():
    sections = [
        {
            "section_name": "Chorus",
            "duration_ms": 25000,
            "lines": [
                "Line one", "Line two", "Line three",
                "Line four", "Line five", "Line six",
                "Line seven",
            ],
        }
    ]
    result = check_chorus_memorability(sections)
    assert result["passed"] is False


def test_chorus_no_repetition_fails():
    sections = [
        {
            "section_name": "Chorus",
            "duration_ms": 25000,
            "lines": [
                "Alpha beta gamma delta",
                "Epsilon zeta eta theta",
                "Iota kappa lambda mu",
            ],
        }
    ]
    result = check_chorus_memorability(sections)
    assert result["passed"] is False


def test_no_chorus_section_passes():
    sections = [
        {
            "section_name": "Verse 1",
            "duration_ms": 30000,
            "lines": ["Some verse line"],
        }
    ]
    result = check_chorus_memorability(sections)
    assert result["passed"] is True


def test_chorus_case_insensitive_detection():
    sections = [
        {
            "section_name": "CHORUS",
            "duration_ms": 25000,
            "lines": [
                "Shine bright like a diamond",
                "Shine bright like a diamond",
                "Shine bright like a diamond tonight",
            ],
        }
    ]
    result = check_chorus_memorability(sections)
    assert result["passed"] is True


def test_chorus_pre_chorus_not_treated_as_chorus():
    """Pre-Chorus must NOT be subjected to chorus memorability rules."""
    sections = [
        {
            "section_name": "Pre-Chorus",
            "duration_ms": 12000,
            "lines": ["Building up", "Getting ready"],
        }
    ]
    result = check_chorus_memorability(sections)
    assert result["passed"] is True


def test_chorus_prechorus_variant_not_treated_as_chorus():
    sections = [
        {
            "section_name": "PreChorus",
            "duration_ms": 12000,
            "lines": ["Building up"],
        }
    ]
    result = check_chorus_memorability(sections)
    assert result["passed"] is True


def test_chorus_avg_line_too_short_fails():
    sections = [
        {
            "section_name": "Chorus",
            "duration_ms": 25000,
            "lines": ["Hi", "Oh", "Ah"],
        }
    ]
    result = check_chorus_memorability(sections)
    assert result["passed"] is False


def test_chorus_avg_line_too_long_fails():
    sections = [
        {
            "section_name": "Chorus",
            "duration_ms": 25000,
            "lines": [
                "A" * 90,
                "B" * 90,
                "C" * 90,
            ],
        }
    ]
    result = check_chorus_memorability(sections)
    assert result["passed"] is False


# ---------------------------------------------------------------------------
# check_duration_sanity
# ---------------------------------------------------------------------------


def test_duration_pop_in_range_passes():
    plan = {
        "sections": [
            {"section_name": "Intro", "duration_ms": 10000},
            {"section_name": "Verse", "duration_ms": 30000},
            {"section_name": "Chorus", "duration_ms": 25000},
            {"section_name": "Verse 2", "duration_ms": 30000},
            {"section_name": "Chorus 2", "duration_ms": 25000},
            {"section_name": "Outro", "duration_ms": 15000},
        ]
    }
    metadata = {"genre": "Pop"}
    result = check_duration_sanity(plan, metadata)
    assert result["passed"] is True


def test_duration_pop_too_long_fails():
    plan = {
        "sections": [
            {"section_name": "Verse", "duration_ms": 120000},
            {"section_name": "Chorus", "duration_ms": 120000},
            {"section_name": "Outro", "duration_ms": 60000},
        ]
    }
    metadata = {"genre": "Pop"}
    result = check_duration_sanity(plan, metadata)
    assert result["passed"] is False


def test_duration_pop_too_short_fails():
    plan = {
        "sections": [
            {"section_name": "Verse", "duration_ms": 30000},
            {"section_name": "Chorus", "duration_ms": 25000},
        ]
    }
    metadata = {"genre": "Pop"}
    result = check_duration_sanity(plan, metadata)
    assert result["passed"] is False


def test_duration_unknown_genre_uses_default():
    plan = {
        "sections": [
            {"section_name": "Verse", "duration_ms": 60000},
            {"section_name": "Chorus", "duration_ms": 60000},
        ]
    }
    metadata = {"genre": "Unknown Genre"}
    result = check_duration_sanity(plan, metadata)
    assert result["passed"] is True


def test_duration_long_intro_warns():
    plan = {
        "sections": [
            {"section_name": "Intro", "duration_ms": 30000},
            {"section_name": "Verse", "duration_ms": 30000},
            {"section_name": "Chorus", "duration_ms": 25000},
            {"section_name": "Verse 2", "duration_ms": 30000},
            {"section_name": "Outro", "duration_ms": 15000},
        ]
    }
    metadata = {"genre": "Pop"}
    result = check_duration_sanity(plan, metadata)
    assert any("intro" in issue.lower() for issue in result.get("issues", []))


def test_duration_no_metadata_uses_default():
    plan = {
        "sections": [
            {"section_name": "Verse", "duration_ms": 60000},
            {"section_name": "Chorus", "duration_ms": 60000},
        ]
    }
    result = check_duration_sanity(plan, {})
    assert result["passed"] is True


def test_duration_jazz_long_passes():
    plan = {
        "sections": [
            {"section_name": "Intro", "duration_ms": 30000},
            {"section_name": "Head", "duration_ms": 60000},
            {"section_name": "Solo 1", "duration_ms": 90000},
            {"section_name": "Solo 2", "duration_ms": 90000},
            {"section_name": "Head Out", "duration_ms": 60000},
            {"section_name": "Outro", "duration_ms": 30000},
        ]
    }
    metadata = {"genre": "Jazz"}
    result = check_duration_sanity(plan, metadata)
    assert result["passed"] is True


def test_duration_punk_short_passes():
    plan = {
        "sections": [
            {"section_name": "Verse", "duration_ms": 20000},
            {"section_name": "Chorus", "duration_ms": 20000},
            {"section_name": "Verse 2", "duration_ms": 20000},
            {"section_name": "Chorus 2", "duration_ms": 20000},
            {"section_name": "Outro", "duration_ms": 10000},
        ]
    }
    metadata = {"genre": "Punk"}
    result = check_duration_sanity(plan, metadata)
    assert result["passed"] is True


def test_duration_short_verse_warns():
    plan = {
        "sections": [
            {"section_name": "Intro", "duration_ms": 10000},
            {"section_name": "Verse", "duration_ms": 10000},
            {"section_name": "Chorus", "duration_ms": 25000},
            {"section_name": "Verse 2", "duration_ms": 30000},
            {"section_name": "Chorus 2", "duration_ms": 25000},
            {"section_name": "Outro", "duration_ms": 15000},
        ]
    }
    metadata = {"genre": "Pop"}
    result = check_duration_sanity(plan, metadata)
    assert any("verse" in issue.lower() for issue in result.get("issues", []))


# ---------------------------------------------------------------------------
# evaluate_plan — aggregator
# ---------------------------------------------------------------------------


def test_evaluate_plan_all_pass():
    params = _make_plan(
        sections=[
            {"section_name": "Intro", "duration_ms": 15000, "lines": [],
             "positive_local_styles": ["sparse", "quiet"], "negative_local_styles": []},
            {"section_name": "Verse 1", "duration_ms": 30000,
             "lines": ["I walk along the road today and smile", "The sun is shining bright upon my way",
                        "I feel the gentle wind upon my face"],
             "positive_local_styles": ["acoustic guitar"], "negative_local_styles": ["electronic"]},
            {"section_name": "Chorus", "duration_ms": 30000,
             "lines": ["We rise together into the light", "We rise together burning so bright",
                        "We rise together into the light", "And soar into the open sky tonight"],
             "positive_local_styles": ["full band", "drums", "loud"],
             "negative_local_styles": ["sparse"]},
            {"section_name": "Verse 2", "duration_ms": 30000,
             "lines": ["The road is long and winding still ahead", "But every step is worth the thrill we feel",
                        "With hope and love we carry on and on"],
             "positive_local_styles": ["acoustic guitar", "strings"],
             "negative_local_styles": ["electronic"]},
            {"section_name": "Outro", "duration_ms": 15000, "lines": [],
             "positive_local_styles": ["sparse", "soft", "quiet"],
             "negative_local_styles": ["drums", "loud"]},
        ],
        positive_global_styles=["pop", "acoustic guitar", "warm vocals", "piano"],
        negative_global_styles=["distorted", "electronic", "heavy metal", "screaming"],
        metadata={"genre": "Pop", "mood": "Uplifting"},
    )
    result = evaluate_plan(params)
    assert result["overall_passed"] is True
    assert "checks" in result


def test_evaluate_plan_some_fail():
    params = _make_plan(
        sections=[
            {"section_name": "Verse 1", "duration_ms": 30000,
             "lines": ["Hi", "I walk along the endless winding road beneath the stars at midnight"],
             "positive_local_styles": ["beautiful"], "negative_local_styles": []},
        ],
        positive_global_styles=["beautiful", "professional"],
        negative_global_styles=[],
        metadata={"genre": "Pop", "mood": "Happy"},
    )
    result = evaluate_plan(params)
    assert result["overall_passed"] is False
    # Should have multiple failed checks
    failed = [c for c in result["checks"] if not c["passed"]]
    assert len(failed) >= 2


def test_evaluate_plan_all_fail():
    params = _make_plan(
        sections=[
            {"section_name": "Part A", "duration_ms": 30000,
             "lines": ["Hi", "I walk along the winding road beneath the starry sky at midnight tonight now"],
             "positive_local_styles": ["amazing"], "negative_local_styles": ["epic"]},
            {"section_name": "Part B", "duration_ms": 30000,
             "lines": ["Short", "Super very extremely incredibly long and wordy sentence of many syllables"],
             "positive_local_styles": ["nice"], "negative_local_styles": []},
            {"section_name": "Part C", "duration_ms": 30000,
             "lines": ["Yo", "Another enormously long descriptive sentence with lots of extra syllables"],
             "positive_local_styles": ["cool"], "negative_local_styles": []},
        ],
        positive_global_styles=["beautiful", "professional", "amazing"],
        negative_global_styles=[],
        metadata={"genre": "Pop", "mood": "Happy"},
    )
    result = evaluate_plan(params)
    assert result["overall_passed"] is False


def test_evaluate_plan_returns_structured_result():
    params = _make_plan(
        sections=[
            {"section_name": "Intro", "duration_ms": 10000, "lines": [],
             "positive_local_styles": ["quiet"], "negative_local_styles": []},
            {"section_name": "Verse", "duration_ms": 30000,
             "lines": ["Walking down the road", "Feeling free and bold"],
             "positive_local_styles": ["acoustic"], "negative_local_styles": []},
            {"section_name": "Chorus", "duration_ms": 25000,
             "lines": ["Shine on shine on bright", "Shine on through the night",
                        "Shine on shine on bright"],
             "positive_local_styles": ["full", "drums"], "negative_local_styles": []},
            {"section_name": "Outro", "duration_ms": 10000, "lines": [],
             "positive_local_styles": ["soft"], "negative_local_styles": []},
        ],
        positive_global_styles=["pop", "piano", "acoustic"],
        negative_global_styles=["distorted", "heavy", "electronic"],
        metadata={"genre": "Pop", "mood": "Happy"},
    )
    result = evaluate_plan(params)
    assert "overall_passed" in result
    assert "checks" in result
    assert isinstance(result["checks"], list)
    for check in result["checks"]:
        assert "name" in check
        assert "passed" in check


def test_evaluate_plan_handles_none_composition_plan():
    """evaluate_plan must not crash when composition_plan is None."""
    result = evaluate_plan({"composition_plan": None})
    assert result["status"] == "success"
    assert result["overall_passed"] is False


def test_evaluate_plan_handles_none_metadata():
    result = evaluate_plan({"composition_plan": {"sections": []}, "metadata": None})
    assert result["status"] == "success"


def test_metric_consistency_handles_none_lines():
    """sections with lines=None must not crash."""
    sections = [{"section_name": "V1", "lines": None}]
    result = check_metric_consistency(sections, "en")
    assert result["passed"] is True
