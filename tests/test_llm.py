import json

import pytest

from mutant2edge.llm.client import LLMClient, LLMError, parse_body, response_text

OK_BODY = {
    "type": "message", "model": "m", "stop_reason": "end_turn", "credits_consumed": 0.02,
    "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "hel"}, {"type": "text", "text": "lo"}],
    "usage": {"input_tokens": 10, "output_tokens": 7, "output_tokens_details": {"thinking_tokens": 4}},
}


class FakeClient(LLMClient):
    """LLMClient whose HTTP call returns queued bodies instead of calling KIE."""

    def __init__(self, bodies, tmp_path):
        super().__init__(model="m", base_url="http://x", cache_dir=tmp_path / "cache",
                         log_path=tmp_path / "log.jsonl", max_retries=2)
        self.bodies, self.posts = list(bodies), 0

    def _post(self, prompt, system):
        self.posts += 1
        return self.bodies.pop(0)


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr("mutant2edge.llm.client.time.sleep", lambda s: None)


def test_text_skips_thinking_blocks():
    assert response_text(OK_BODY) == "hello"


def test_kie_error_body_raises():
    with pytest.raises(LLMError):
        parse_body({"code": 500, "msg": "The page does not exist", "data": None})


def test_second_identical_call_comes_from_cache(tmp_path):
    c = FakeClient([OK_BODY], tmp_path)
    first = c.complete("hi", prompt_version="v1")
    second = c.complete("hi", prompt_version="v1")
    assert c.posts == 1
    assert (first.cached, second.cached) == (False, True)
    assert second.text == "hello" and second.credits == 0.0
    assert c.stats.calls == 1 and c.stats.cached_calls == 1 and c.stats.credits == pytest.approx(0.02)


def test_repeat_index_is_a_separate_cache_entry(tmp_path):
    c = FakeClient([OK_BODY, OK_BODY], tmp_path)
    c.complete("hi", repeat=0)
    c.complete("hi", repeat=1)
    assert c.posts == 2


def test_retries_then_succeeds(tmp_path):
    c = FakeClient([{"code": 503, "msg": "busy"}, OK_BODY], tmp_path)
    assert c.complete("hi").text == "hello"
    assert c.posts == 2


def test_gives_up_after_max_retries(tmp_path):
    c = FakeClient([{"code": 500, "msg": "x"}] * 3, tmp_path)
    with pytest.raises(LLMError):
        c.complete("hi")
    assert c.posts == 3


def test_every_call_is_logged(tmp_path):
    c = FakeClient([OK_BODY], tmp_path)
    c.complete("hi", system="sys", prompt_version="v1")
    c.complete("hi", system="sys", prompt_version="v1")
    lines = [json.loads(l) for l in (tmp_path / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [l["cached"] for l in lines] == [False, True]
    assert lines[0]["prompt"] == "hi" and lines[0]["prompt_version"] == "v1"