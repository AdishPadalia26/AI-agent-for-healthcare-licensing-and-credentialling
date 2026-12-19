"""Local, no-cloud behaviour: provider selection, vision OCR, and free-tier quota safety."""
from dataclasses import replace
from types import SimpleNamespace

import pymupdf
import pytest

from credentialing import llm as llm_module
from credentialing.fields import extract_fields
from credentialing.llm import GeminiProvider, LLMError, LocalProvider, build_embedder, build_llm
from credentialing.mapping import Mapper
from credentialing.ocr import AutoOcr, DocumentRef, GeminiVisionOcr, LocalPdfOcr, OcrError, build_ocr
from credentialing.pipeline import run_pipeline
from credentialing.retrieval import CachedEmbedder, InMemoryStore, NullStore, ResilientStore, build_store


def blank_pdf() -> bytes:
    doc = pymupdf.open()
    doc.new_page()
    data = doc.tobytes()
    doc.close()
    return data


class Reader(LocalProvider):
    name = "reader"

    def __init__(self):
        self.calls = 0

    def read_document(self, data, mime_type):
        self.calls += 1
        return f"Line one from {mime_type}\nLine two"


class FakeModels:
    def __init__(self, failures=()):
        self.failures, self.calls, self.models_used = list(failures), 0, []

    def generate_content(self, **kwargs):
        self.calls += 1
        self.models_used.append(kwargs["model"])
        if self.failures:
            raise self.failures.pop(0)
        return SimpleNamespace(text='{"full_name": "A B"}')


def gemini(settings, models, **overrides):
    defaults = {"gemini_min_interval_seconds": 0, "gemini_fallback_models": ()}
    configured = replace(settings, gemini_api_key="x", **{**defaults, **overrides})
    return GeminiProvider(configured, SimpleNamespace(models=models))


@pytest.fixture(autouse=True)
def no_real_sleep(monkeypatch):
    sleeps = []
    monkeypatch.setattr(llm_module.time, "sleep", sleeps.append)
    return sleeps


def test_auto_uses_local_without_key_and_gemini_with_key(settings):
    assert isinstance(build_llm(replace(settings, llm_provider="auto", gemini_api_key=None)), LocalProvider)
    assert isinstance(build_llm(replace(settings, llm_provider="auto", gemini_api_key="k")), GeminiProvider)


def test_auto_ocr_never_spends_quota_on_digital_pdf(cv_bytes):
    reader = Reader()
    assert AutoOcr(reader).analyze(DocumentRef(data=cv_bytes)).lines
    assert reader.calls == 0


@pytest.mark.parametrize("data,mime", [(blank_pdf(), "application/pdf"), (b"\x89PNG....", "image/png"), (b"\xff\xd8....", "image/jpeg")])
def test_auto_ocr_uses_vision_for_scans_and_images(data, mime):
    result = AutoOcr(Reader()).analyze(DocumentRef(data=data))
    assert result.lines[0] == f"Line one from {mime}"


def test_scan_without_key_explains_what_to_do():
    with pytest.raises(OcrError, match="GEMINI_API_KEY"):
        AutoOcr(LocalProvider()).analyze(DocumentRef(data=blank_pdf()))


def test_vision_rejects_unknown_types():
    with pytest.raises(OcrError, match="Unsupported"):
        GeminiVisionOcr(Reader()).analyze(DocumentRef(data=b"GIF89a"))


def test_build_ocr_auto_needs_no_aws(settings):
    assert isinstance(build_ocr(replace(settings, ocr_provider="auto"), LocalProvider()), AutoOcr)
    assert isinstance(build_ocr(replace(settings, ocr_provider="local")), LocalPdfOcr)


def test_default_embeddings_make_no_api_calls(settings):
    class NoEmbed(LocalProvider):
        def embed(self, texts):
            raise AssertionError("embedding API must not be called by default")

    assert build_embedder(settings, NoEmbed())(["hello"])


def test_cached_embedder_batches_and_reuses():
    calls = []

    def embed(batch):
        calls.append(len(batch))
        return [[0.0]] * len(batch)

    embedder = CachedEmbedder(embed, batch_size=100)
    embedder.prime([f"q{i}" for i in range(250)])
    assert calls == [100, 100, 50]
    embedder(["q0", "q249"])
    assert len(calls) == 3


def test_full_form_mapping_makes_few_embedding_calls(form_bytes, record, settings):
    calls = []

    def embed(batch):
        calls.append(len(batch))
        return LocalProvider().embed(batch)

    store = InMemoryStore(CachedEmbedder(embed))
    store.index_chunks("job", ["some provider text"])
    Mapper(LocalProvider(), settings, store).map(extract_fields(form_bytes), record, "job")
    assert len(calls) <= 6


def test_embedding_outage_does_not_fail_job(form_bytes, cv_bytes, settings):
    def down(batch):
        raise LLMError("quota")

    store = ResilientStore(InMemoryStore(CachedEmbedder(down)))
    llm = LocalProvider()
    result = run_pipeline(DocumentRef(data=cv_bytes), form_bytes, LocalPdfOcr(), llm, store, settings, "job")
    assert len(result.mapped) == 418 and store.degraded


def test_offline_mode_is_disclosed(form_bytes, cv_bytes, settings):
    llm = LocalProvider()
    result = run_pipeline(DocumentRef(data=cv_bytes), form_bytes, LocalPdfOcr(), llm, NullStore(), settings)
    assert "Offline mode" in result.warnings[0]


def test_pacing_spaces_requests(settings, no_real_sleep):
    provider = gemini(settings, FakeModels(), gemini_min_interval_seconds=13)
    provider.extract_provider("a")
    provider.extract_provider("b")
    assert no_real_sleep and no_real_sleep[0] > 12


def test_rate_limit_waits_then_succeeds(settings, no_real_sleep):
    models = FakeModels([RuntimeError("429 RESOURCE_EXHAUSTED")])
    assert gemini(settings, models).extract_provider("a") == {"full_name": "A B"}
    assert no_real_sleep == [30]


def test_exhausted_quota_gives_clear_error(settings):
    models = FakeModels([RuntimeError("429 RESOURCE_EXHAUSTED")] * 3)
    with pytest.raises(LLMError, match="quota or rate limit"):
        gemini(settings, models).extract_provider("a")


OVERLOADED = "503 UNAVAILABLE. This model is currently experiencing high demand."


def test_overloaded_model_falls_back(settings):
    models = FakeModels([RuntimeError(OVERLOADED)] * 3)
    provider = gemini(settings, models, gemini_model="primary", gemini_fallback_models=("backup",))
    assert provider.extract_provider("a") == {"full_name": "A B"}
    assert models.models_used == ["primary", "primary", "primary", "backup"]


def test_all_models_overloaded_raises(settings):
    models = FakeModels([RuntimeError(OVERLOADED)] * 6)
    provider = gemini(settings, models, gemini_model="primary", gemini_fallback_models=("backup",))
    with pytest.raises(LLMError):
        provider.extract_provider("a")
    assert models.calls == 6


def test_billing_error_does_not_try_other_models(settings):
    models = FakeModels([RuntimeError("402 RESOURCE_EXHAUSTED. Your prepayment credits are depleted.")])
    provider = gemini(settings, models, gemini_model="primary", gemini_fallback_models=("backup",))
    with pytest.raises(LLMError, match="credits are depleted"):
        provider.extract_provider("a")
    assert models.models_used == ["primary"]


def test_depleted_credits_fail_fast(settings, no_real_sleep):
    models = FakeModels([RuntimeError("402 RESOURCE_EXHAUSTED. Your prepayment credits are depleted.")])
    with pytest.raises(LLMError, match="credits are depleted"):
        gemini(settings, models).extract_provider("a")
    assert models.calls == 1 and not no_real_sleep


class FakeGroq:
    def __init__(self, failures=()):
        self.failures, self.payloads = list(failures), []

    def __call__(self, payload):
        self.payloads.append(payload)
        if self.failures:
            raise self.failures.pop(0)
        return {"choices": [{"message": {"content": '{"mappings": [], "full_name": "A B"}'}}]}


def groq(settings, transport, **overrides):
    defaults = {"groq_min_interval_seconds": 0, "groq_fallback_models": ("qwen/qwen3.8-27b",), "groq_model": "openai/gpt-oss-120b"}
    from credentialing.llm import GroqProvider

    return GroqProvider(replace(settings, **{**defaults, **overrides}), transport)


def test_auto_prefers_groq_when_key_present(settings):
    from credentialing.llm import GroqProvider

    assert isinstance(build_llm(replace(settings, llm_provider="auto", groq_api_key="k", gemini_api_key="g")), GroqProvider)


def test_groq_sends_json_mode_and_low_reasoning(settings):
    transport = FakeGroq()
    assert groq(settings, transport).extract_provider("cv") == {"mappings": [], "full_name": "A B"}
    payload = transport.payloads[0]
    assert payload["response_format"] == {"type": "json_object"} and payload["reasoning_effort"] == "low"


def test_groq_rate_limit_falls_back_to_second_model(settings, no_real_sleep):
    transport = FakeGroq([RuntimeError("429 rate_limit_exceeded")] * 3)
    groq(settings, transport).map_fields([], {})
    assert [p["model"] for p in transport.payloads] == ["openai/gpt-oss-120b"] * 3 + ["qwen/qwen3.8-27b"]
    assert "reasoning_effort" not in transport.payloads[-1]


def test_groq_map_requests_reserve_fewer_tokens_and_rotate_models(settings):
    transport = FakeGroq()
    provider = groq(settings, transport)
    provider.map_fields([], {}, ["excerpt"])
    provider.map_fields([], {})
    assert [p["model"] for p in transport.payloads] == ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"]
    from credentialing.llm import EXTRACT_MAX_TOKENS, MAP_MAX_TOKENS

    assert transport.payloads[0]["max_completion_tokens"] == MAP_MAX_TOKENS < EXTRACT_MAX_TOKENS
    assert '"document_excerpts": ["excerpt"]' in transport.payloads[0]["messages"][0]["content"]
    assert provider.parallelism == 2


def test_groq_waits_as_long_as_retry_after_says(settings, no_real_sleep):
    from credentialing.llm import RateLimited

    limited = RateLimited("429 rate_limit_exceeded")
    limited.retry_after = 7.5
    transport = FakeGroq([limited])
    provider = groq(settings, transport, groq_fallback_models=())
    provider.extract_provider("cv")
    assert len(transport.payloads) == 2
    assert no_real_sleep and 7 < no_real_sleep[0] <= 7.5


def test_groq_duration_parsing():
    from credentialing.llm import _duration_seconds

    assert _duration_seconds("7.66s") == 7.66
    assert _duration_seconds("1m2.5s") == 62.5
    assert _duration_seconds("450ms") == 0.45
    assert _duration_seconds("") is None


def test_low_budget_pauses_that_model(settings, no_real_sleep):
    provider = groq(settings, FakeGroq())
    provider._note_budget("openai/gpt-oss-120b", {"x-ratelimit-remaining-tokens": "900", "x-ratelimit-reset-tokens": "12s"})
    provider._pace("openai/gpt-oss-120b")
    assert no_real_sleep and 11 < no_real_sleep[0] <= 12
    no_real_sleep.clear()
    provider._pace("qwen/qwen3.8-27b")
    assert not no_real_sleep


def test_openrouter_adds_a_parallel_lane(settings):
    transport = FakeGroq()
    provider = groq(settings, transport, openrouter_api_key="k", openrouter_models=("nvidia/nemotron-3.5-super-vl:free",))
    assert provider.parallelism == 3
    for _ in range(3):
        provider.map_fields([], {})
    last = transport.payloads[-1]
    assert last["model"] == "nvidia/nemotron-3.5-super-vl:free"
    assert "max_tokens" in last and "max_completion_tokens" not in last and "reasoning_effort" not in last


def test_openrouter_alone_is_enough(settings):
    from credentialing.llm import GroqProvider

    provider = GroqProvider(replace(settings, groq_api_key=None, openrouter_api_key="k", openrouter_models=("m:free",)))
    assert provider.model == "openrouter:m:free" and provider.parallelism == 1


@pytest.mark.parametrize(
    "reply",
    ['<think>plan it</think>{"mappings": []}', 'Here you go:\n{"mappings": []}\nDone.', '```json\n{"mappings": []}\n```'],
)
def test_parse_json_tolerates_wrapped_replies(reply):
    from credentialing.llm import parse_json

    assert parse_json(reply) == {"mappings": []}


class Replies:
    """Transport returning one reply per call, recording which model was asked."""

    def __init__(self, *replies):
        self.replies, self.models = list(replies), []

    def __call__(self, payload):
        self.models.append(payload["model"])
        content, finish = self.replies.pop(0)
        return {"choices": [{"message": {"content": content}, "finish_reason": finish}]}


@pytest.mark.parametrize("bad", [("not json at all", "stop"), ('{"mappings": [', "length")])
def test_unreadable_reply_moves_to_next_lane_at_once(settings, no_real_sleep, bad):
    transport = Replies(bad, ('{"mappings": [{"id": "f1", "chosen_key": "npi", "confidence": 0.9}]}', "stop"))
    result = groq(settings, transport).map_fields([], {})
    assert transport.models == ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"]
    assert result == [{"id": "f1", "chosen_key": "npi", "confidence": 0.9, "_lane": "qwen/qwen3.8-27b"}]
    assert not no_real_sleep


def test_reasons_name_the_answering_model(form_bytes, record, settings):
    from credentialing.fields import extract_fields

    class Answer(LocalProvider):
        def map_fields(self, fields, candidates, excerpts=None):
            return [{"id": f["id"], "chosen_key": "education[0].institution", "confidence": 0.9, "_lane": "qwen/qwen3.8-27b"} for f in fields if f["field_name"] == "Text1"]

    result = {m["field_name"]: m for m in Mapper(Answer(), settings).map(extract_fields(form_bytes), record)}
    assert "answered by qwen/qwen3.8-27b" in result["Text1"]["reasons"]


def test_scan_without_a_vision_model_explains(settings):
    with pytest.raises(OcrError, match="OPENROUTER_VISION_MODELS"):
        AutoOcr(groq(settings, FakeGroq(), openrouter_vision_models=())).analyze(DocumentRef(data=blank_pdf()))


def test_scan_is_read_page_by_page_through_the_vision_model(settings):
    class Vision(FakeGroq):
        def __call__(self, payload):
            self.payloads.append(payload)
            return {"choices": [{"message": {"content": "Dr. Ada Example\nNPI 1234567893"}, "finish_reason": "stop"}]}

    transport = Vision()
    result = AutoOcr(groq(settings, transport, openrouter_vision_models=("vendor/vision-model",))).analyze(DocumentRef(data=blank_pdf()))
    assert result.lines == ["Dr. Ada Example", "NPI 1234567893"] and result.from_image
    sent = transport.payloads[0]
    assert sent["model"] == "vendor/vision-model"
    assert sent["messages"][0]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_cut_off_page_transcription_is_an_error_not_partial_text(settings):
    class CutOff(FakeGroq):
        def __call__(self, payload):
            return {"choices": [{"message": {"content": "Dr. Ada"}, "finish_reason": "length"}]}

    provider = groq(settings, CutOff(), openrouter_vision_models=("vendor/vision-model",), )
    provider._vision_retries = 1
    with pytest.raises(OcrError, match="could not be read"):
        AutoOcr(provider).analyze(DocumentRef(data=blank_pdf()))


def test_confirmed_mappings_survive_restart(tmp_path, settings):
    embed = LocalProvider().embed
    path = tmp_path / "confirmed.json"
    InMemoryStore(embed, path).add_confirmed("Office Name", "employment_history[0].employer")
    hit = InMemoryStore(embed, path).search_confirmed("Office Name")[0]
    assert hit.chosen_key == "employment_history[0].employer" and hit.score == 1.0


def test_build_store_is_resilient_without_elasticsearch(settings, tmp_path):
    store = build_store(replace(settings, elasticsearch_url=None, data_dir=tmp_path), LocalProvider().embed)
    assert isinstance(store, ResilientStore)
