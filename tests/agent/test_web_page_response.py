"""A base URL that serves a web page: one request, and copy that says to check the address."""

import gzip
from types import SimpleNamespace

import httpx
import pytest
from openai import OpenAI

from agent.error_classifier import classify_api_error
from agent.served_model import install_llm_response_hook
from agent.turn_failure_copy import nonretryable_copy

_PAGE = b"<!doctype html><html><head><title>Open WebUI</title></head><body>app</body></html>"
_BASE = "http://user:s3cret@box.example:3000/?key=abc"


def _call(status, body, *, stream, headers=None):
    """What the chat wire gets from a server giving this answer: the reply text, or the raised error."""
    reply = httpx.Response(status, headers={"content-type": "text/html; charset=utf-8", **(headers or {})}, stream=httpx.ByteStream(body))
    http = httpx.Client(transport=httpx.MockTransport(lambda request: reply))
    client = install_llm_response_hook(OpenAI(
        api_key="k", base_url="http://box.example:3000", max_retries=0, http_client=http))
    try:
        answer = client.chat.completions.create(
            model="m", messages=[{"role": "user", "content": "hi"}], stream=stream)
        return "".join(c.choices[0].delta.content or "" for c in answer) if stream else answer
    except Exception as exc:
        return exc


@pytest.mark.parametrize("stream", [True, False])
@pytest.mark.parametrize("status,body,headers", [
    (200, _PAGE, None), (200, gzip.compress(_PAGE), {"content-encoding": "gzip"}), (404, _PAGE, None)])
def test_web_page_is_not_retried_and_names_the_address_without_credentials(stream, status, body, headers):
    error = _call(status, body, stream=stream, headers=headers)
    assert isinstance(error, Exception)
    verdict = classify_api_error(error, provider="custom", model="m", base_url=_BASE)
    assert (verdict.retryable, verdict.should_fallback) == (False, True)
    copy = nonretryable_copy(verdict, provider="custom", model="m", summary="", agent=SimpleNamespace())
    assert "http://box.example:3000 returned a web page" in copy and "base URL" in copy
    assert "s3cret" not in copy and "abc" not in copy


def test_proxy_error_page_and_mislabelled_stream_keep_working():
    outage = classify_api_error(_call(502, _PAGE, stream=True), provider="custom", model="m", base_url=_BASE)
    assert (outage.reason.value, outage.retryable) == ("server_error", True)
    chunk = b'data: {"id":"x","object":"chat.completion.chunk","created":1,"model":"m","choices":[{"index":0,"delta":{"content":"<html> ok"}}]}\n\n'
    assert _call(200, chunk + b"data: [DONE]\n\n", stream=True) == "<html> ok"
