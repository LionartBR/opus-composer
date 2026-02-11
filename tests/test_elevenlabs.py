#! tests/test_elevenlabs.py
#
# Tests for ElevenLabs shell: error parsing and response handling.

from src.shell.elevenlabs import _safe_parse_error


class _MockJsonResponse:
    """Mock response that returns valid JSON."""

    def __init__(self, data):
        self._data = data
        self.text = str(data)

    def json(self):
        return self._data


class _MockHtmlResponse:
    """Mock response where json() raises ValueError."""

    def __init__(self, text):
        self.text = text

    def json(self):
        raise ValueError("No JSON")


def test_safe_parse_error_with_json_response():
    resp = _MockJsonResponse({"detail": "Invalid API key"})
    result = _safe_parse_error(resp)
    assert "Invalid API key" in result


def test_safe_parse_error_with_html_response():
    resp = _MockHtmlResponse("<html><body>Server Error</body></html>")
    result = _safe_parse_error(resp)
    assert "Server Error" in result


def test_safe_parse_error_with_empty_text():
    resp = _MockHtmlResponse("")
    result = _safe_parse_error(resp)
    assert result == "Unknown error"


def test_safe_parse_error_with_none_response():
    result = _safe_parse_error(None)
    assert "Unknown error" in result


def test_safe_parse_error_truncates_long_html():
    long_html = "X" * 1000
    resp = _MockHtmlResponse(long_html)
    result = _safe_parse_error(resp)
    assert len(result) == 500
