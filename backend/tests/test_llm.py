import io
import json
import time
import urllib.error
from email.message import Message

import pytest

from app.core.config import settings
from app.services import llm, matching


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return json.dumps(self.payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def completion(content):
    return {"choices": [{"message": {"content": content}}]}


def http_error(code, headers=None, body=None):
    message = Message()
    for key, value in (headers or {}).items():
        message[key] = value
    payload = json.dumps(body or {"error": {"message": "erreur de test"}}).encode()
    return urllib.error.HTTPError("https://openrouter.ai/api/v1/chat/completions", code, "err", message, io.BytesIO(payload))


@pytest.fixture
def openrouter(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openrouter")
    monkeypatch.setattr(settings, "openrouter_api_key", "sk-or-test")
    monkeypatch.setattr(settings, "openrouter_model", "google/gemma-4-26b-a4b-it:free")
    monkeypatch.setattr(settings, "ollama_enabled", True)
    monkeypatch.setattr(settings, "openrouter_min_interval", 0)
    monkeypatch.setattr(llm, "_cooldown_until", 0.0)
    monkeypatch.setattr(llm, "_last_error", None)
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)


def script(monkeypatch, steps):
    """steps : reponses (dict) ou exceptions renvoyees dans l'ordre ; enregistre les requetes envoyees."""
    sent, queue = [], list(steps)

    def fake_urlopen(request, timeout=None):
        sent.append({"url": request.full_url, "headers": {k.lower(): v for k, v in request.header_items()}, "body": json.loads(request.data.decode())})
        step = queue.pop(0)
        if isinstance(step, Exception):
            raise step
        return FakeResponse(step)

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)
    return sent


def test_openrouter_request_shape_and_json_parsing(openrouter, monkeypatch):
    sent = script(monkeypatch, [completion('```json\n{"status": "found"}\n```')])
    result = llm.chat_json([{"role": "user", "content": "Reponds en JSON"}], temperature=0.2)
    assert result == {"status": "found"}
    request = sent[0]
    assert request["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert request["headers"]["authorization"] == "Bearer sk-or-test"
    assert request["body"]["model"] == "google/gemma-4-26b-a4b-it:free"
    assert request["body"]["response_format"] == {"type": "json_object"}
    assert request["body"]["reasoning"] == {"effort": "none"}
    assert request["body"]["temperature"] == 0.2
    assert request["body"]["max_tokens"] >= settings.openrouter_max_tokens


def test_openrouter_retries_without_optional_params_after_400(openrouter, monkeypatch):
    sent = script(monkeypatch, [http_error(400), completion('{"ok": true}')])
    assert llm.chat_json([{"role": "user", "content": "x"}]) == {"ok": True}
    assert "reasoning" in sent[0]["body"] and "reasoning" not in sent[1]["body"] and "response_format" not in sent[1]["body"]


def test_openrouter_short_429_is_retried(openrouter, monkeypatch):
    sent = script(monkeypatch, [http_error(429, {"Retry-After": "2"}), completion('{"ok": true}')])
    assert llm.chat_json([{"role": "user", "content": "x"}]) == {"ok": True}
    assert len(sent) == 2 and llm.available()


def test_openrouter_daily_quota_suspends_calls(openrouter, monkeypatch):
    reset_ms = str(int((time.time() + 3 * 3600) * 1000))
    sent = script(monkeypatch, [http_error(429, {"X-RateLimit-Reset": reset_ms})])
    assert llm.chat_json([{"role": "user", "content": "x"}]) is None
    assert llm.available() is False and "429" in (llm.status()["error"] or "")
    assert llm.chat_json([{"role": "user", "content": "y"}]) is None
    assert len(sent) == 1  # aucun nouvel appel pendant la suspension


def test_openrouter_bad_key_is_reported(openrouter, monkeypatch):
    script(monkeypatch, [http_error(401)])
    assert llm.chat_json([{"role": "user", "content": "x"}]) is None
    assert "401" in llm.status()["error"] and llm.available() is False


def test_openrouter_without_key_makes_no_call(openrouter, monkeypatch):
    monkeypatch.setattr(settings, "openrouter_api_key", "")
    sent = script(monkeypatch, [])
    assert llm.enabled() is False and llm.available() is False
    assert matching.ask_ollama_name("Jean Dupont") is None and sent == []
    assert llm.status()["error"].startswith("Configuration incomplète") and "OPENROUTER_API_KEY" in llm.status()["error"]


def test_master_switch_disables_openrouter(openrouter, monkeypatch):
    monkeypatch.setattr(settings, "ollama_enabled", False)
    assert llm.enabled() is False and llm.available() is False


def test_status_reports_provider_without_network_call(openrouter, monkeypatch):
    sent = script(monkeypatch, [])
    info = matching.ai_status()["ollama"]
    assert info["provider"] == "openrouter" and info["available"] is True and info["model"] == "google/gemma-4-26b-a4b-it:free"
    assert sent == []


def test_analyze_requirement_uses_llm_method_with_openrouter(openrouter, monkeypatch):
    monkeypatch.setattr(matching, "_embedding_similarity", lambda skill, text: (None, None))
    script(monkeypatch, [completion(json.dumps({"status": "found", "evidence": "Python", "explanation": "Mentionne Python."}))])
    result = matching.analyze_requirement("Python", "Competences : Python, SQL")
    assert result["method"] == "llm" and result["status"] == "found" and result["evidence"] == "Python"


def test_analyze_requirement_falls_back_when_quota_is_exhausted(openrouter, monkeypatch):
    monkeypatch.setattr(matching, "_embedding_similarity", lambda skill, text: (None, None))
    monkeypatch.setattr(llm, "_cooldown_until", time.time() + 600)
    sent = script(monkeypatch, [])
    result = matching.analyze_requirement("Python", "Competences : Python, SQL")
    assert result["method"] == "keyword" and result["status"] == "found" and sent == []


def test_extract_json_tolerates_surrounding_text():
    assert llm._extract_json('Voici : {"a": 1} merci') == {"a": 1}
    assert llm._extract_json("pas de json") is None
    assert llm._extract_json("[1, 2]") is None


# ------------------------------------------------------------------ fournisseur générique compatible OpenAI


@pytest.fixture
def generic(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "llm_base_url", "https://api.mistral.ai/v1")
    monkeypatch.setattr(settings, "llm_api_key", "mk-test")
    monkeypatch.setattr(settings, "llm_model", "mistral-small-latest")
    monkeypatch.setattr(settings, "llm_reasoning_effort", "")
    monkeypatch.setattr(settings, "llm_min_interval", 0)
    monkeypatch.setattr(settings, "ollama_enabled", True)
    monkeypatch.setattr(llm, "_cooldown_until", 0.0)
    monkeypatch.setattr(llm, "_last_error", None)
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)


def test_generic_provider_request_shape(generic, monkeypatch):
    sent = script(monkeypatch, [completion('{"ok": true}')])
    assert llm.chat_json([{"role": "user", "content": "x"}]) == {"ok": True}
    request = sent[0]
    assert request["url"] == "https://api.mistral.ai/v1/chat/completions"
    assert request["headers"]["authorization"] == "Bearer mk-test"
    assert "x-title" not in request["headers"]  # en-têtes propres à OpenRouter : pas envoyés aux autres fournisseurs
    assert request["body"]["model"] == "mistral-small-latest" and request["body"]["response_format"] == {"type": "json_object"}
    assert "reasoning" not in request["body"] and "reasoning_effort" not in request["body"]
    assert llm.label() == "Mistral" and llm.status()["label"] == "Mistral"


def test_generic_provider_sends_reasoning_effort_only_when_configured(generic, monkeypatch):
    monkeypatch.setattr(settings, "llm_reasoning_effort", "none")
    sent = script(monkeypatch, [completion('{"ok": true}')])
    llm.chat_json([{"role": "user", "content": "x"}])
    assert sent[0]["body"]["reasoning_effort"] == "none"


def test_generic_provider_retries_without_optional_params_after_422(generic, monkeypatch):
    sent = script(monkeypatch, [http_error(422), completion('{"ok": true}')])
    assert llm.chat_json([{"role": "user", "content": "x"}]) == {"ok": True}
    assert "response_format" in sent[0]["body"] and "response_format" not in sent[1]["body"]


def test_generic_provider_reports_missing_configuration(generic, monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(settings, "llm_model", "")
    sent = script(monkeypatch, [])
    info = llm.status()
    assert llm.enabled() is False and "LLM_API_KEY" in info["error"] and "LLM_MODEL" in info["error"]
    assert llm.chat_json([{"role": "user", "content": "x"}]) is None or sent == []


@pytest.mark.parametrize("url,expected", [("https://api.groq.com/openai/v1", "Groq"), ("https://generativelanguage.googleapis.com/v1beta/openai/", "Google Gemini"),
                                          ("https://exemple.test/v1", "exemple.test")])
def test_generic_provider_label_from_url(generic, monkeypatch, url, expected):
    monkeypatch.setattr(settings, "llm_base_url", url)
    assert llm.label() == expected


def test_stale_quota_message_is_hidden_after_suspension(generic):
    llm._remember_error("Quota atteint (429).", ttl=60)
    assert llm.status()["error"] == "Quota atteint (429)."
    llm._remember_error("Quota atteint (429).", ttl=-1)  # suspension terminée
    assert llm.status()["error"] is None


def test_think_blocks_are_ignored():
    assert llm._extract_json('<think>je réfléchis {"a": 0}</think>{"a": 1}') == {"a": 1}


# ------------------------------------------------------------------ mode groupé : un seul appel par CV

SPECS = [("Python", []), ("SQL", []), ("Docker", [])]
CV_TEXT = "Compétences : Python, SQL et Git"


def batch_completion(entries):
    return completion(json.dumps({"results": entries}))


def test_batch_makes_one_call_for_all_requirements(openrouter, monkeypatch):
    monkeypatch.setattr(matching, "_embedding_similarity", lambda skill, text: (None, None))
    sent = script(monkeypatch, [batch_completion([
        {"id": 0, "status": "found", "evidence": "Python", "explanation": "Python figure dans les compétences."},
        {"id": 1, "status": "found", "evidence": "SQL", "explanation": "SQL figure dans les compétences."},
        {"id": 2, "status": "not_found", "evidence": None, "explanation": "Docker n'est pas mentionné."}])])
    results = matching.analyze_requirements(SPECS, CV_TEXT)
    assert len(sent) == 1
    payload = json.loads(sent[0]["body"]["messages"][1]["content"])
    assert [item["requirement"] for item in payload["exigences"]] == ["Python", "SQL", "Docker"] and payload["cv_text"] == CV_TEXT
    assert [r["status"] for r in results] == ["found", "found", "not_found"] and {r["method"] for r in results} == {"llm"}


def test_batch_missing_answer_falls_back_without_extra_call(openrouter, monkeypatch):
    monkeypatch.setattr(matching, "_embedding_similarity", lambda skill, text: (None, None))
    sent = script(monkeypatch, [batch_completion([{"id": 0, "status": "found", "evidence": "Python", "explanation": "ok"}])])
    results = matching.analyze_requirements(SPECS, CV_TEXT)
    assert len(sent) == 1
    assert results[0]["method"] == "llm" and results[1]["method"] == "keyword" and results[1]["status"] == "found"  # SQL retrouvé par mots-clés
    assert results[2]["status"] == "not_found"


def test_batch_rejects_invented_evidence_and_caps_unlinked_found(openrouter, monkeypatch):
    monkeypatch.setattr(matching, "_embedding_similarity", lambda skill, text: (None, None))
    sent = script(monkeypatch, [batch_completion([
        {"id": 0, "status": "found", "evidence": "Python expert depuis 10 ans", "explanation": "inventé"},   # preuve non littérale : rejetée
        {"id": 1, "status": "found", "evidence": "Git", "explanation": "Git n'est pas SQL"},                  # aucun lien lexical : plafonné à partiel
        {"id": 2, "status": "not_found", "evidence": None, "explanation": "absent"}])])
    results = matching.analyze_requirements(SPECS, CV_TEXT)
    assert len(sent) == 1
    assert results[0]["method"] == "keyword" and results[0]["status"] == "found" and results[0]["evidence"] == "Python"
    assert results[1]["method"] == "llm" and results[1]["status"] == "partial" and results[1]["evidence"] == "Git"


def test_batch_failure_falls_back_to_keywords_with_a_single_attempt(openrouter, monkeypatch):
    monkeypatch.setattr(matching, "_embedding_similarity", lambda skill, text: (None, None))
    sent = script(monkeypatch, [http_error(500)])
    results = matching.analyze_requirements(SPECS, CV_TEXT)
    assert len(sent) == 1 and {r["method"] for r in results} == {"keyword"}
    assert [r["status"] for r in results] == ["found", "found", "not_found"]


def test_batch_off_makes_one_call_per_requirement(openrouter, monkeypatch):
    monkeypatch.setattr(settings, "llm_batch_mode", "off")
    monkeypatch.setattr(matching, "_embedding_similarity", lambda skill, text: (None, None))
    sent = script(monkeypatch, [completion(json.dumps({"status": "not_found", "evidence": None, "explanation": "x"})) for _ in SPECS])
    results = matching.analyze_requirements(SPECS, CV_TEXT)
    assert len(sent) == 3 and len(results) == 3


def test_batch_is_not_used_by_default_with_ollama(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    monkeypatch.setattr(settings, "llm_batch_mode", "auto")
    assert llm.batch_enabled() is False
    monkeypatch.setattr(settings, "llm_provider", "openai")
    assert llm.batch_enabled() is True


def test_batch_splits_large_offers(openrouter, monkeypatch):
    monkeypatch.setattr(matching, "_embedding_similarity", lambda skill, text: (None, None))
    specs = [(f"Competence{i}", []) for i in range(14)]
    def answer(start, count):
        return batch_completion([{"id": n, "status": "not_found", "evidence": None, "explanation": "absent"} for n in range(count)])
    sent = script(monkeypatch, [answer(0, 12), answer(12, 2)])
    results = matching.analyze_requirements(specs, CV_TEXT)
    assert len(sent) == 2 and len(results) == 14


def test_error_reason_is_read_from_mistral_style_body(generic, monkeypatch):
    body = {"object": "error", "message": "Free mode does not include API usage.", "type": "billing", "code": "2314"}
    script(monkeypatch, [http_error(402, body=body)])
    assert llm.chat_json([{"role": "user", "content": "x"}]) is None
    error = llm.status()["error"]
    assert "402" in error and "Free mode does not include API usage." in error and "2314" in error
    assert llm.available() is False


def test_error_reason_is_read_from_fastapi_and_list_bodies(generic, monkeypatch):
    for body, expected in [({"detail": "Invalid API Key"}, "Invalid API Key"), ([{"error": {"message": "quota gemini", "code": 429}}], "quota gemini")]:
        monkeypatch.setattr(llm, "_cooldown_until", 0.0)
        script(monkeypatch, [http_error(403, body=body)])
        llm.chat_json([{"role": "user", "content": "x"}])
        assert expected in llm.status()["error"]


# ------------------------------------------------------------------ Groq / Cloudflare et fautes de saisie dans .env


def raw_http_error(code, text):
    return urllib.error.HTTPError("https://api.groq.com/openai/v1/chat/completions", code, "err", Message(), io.BytesIO(text.encode()))


def test_remote_requests_send_an_explicit_user_agent(generic, monkeypatch):
    sent = script(monkeypatch, [completion('{"ok": true}')])
    llm.chat_json([{"role": "user", "content": "x"}])
    agent = sent[0]["headers"]["user-agent"]
    assert agent.startswith("CVMatchAI") and "Python-urllib" not in agent  # Cloudflare (Groq) refuse l'agent par défaut de Python
    assert sent[0]["headers"]["accept"] == "application/json"


def test_non_json_403_from_a_firewall_is_explained(generic, monkeypatch):
    script(monkeypatch, [raw_http_error(403, "error code: 1010")])
    assert llm.chat_json([{"role": "user", "content": "x"}]) is None
    error = llm.status()["error"]
    assert "1010" in error and "pare-feu" in error and llm.available() is False


def test_variable_name_copied_into_env_values_is_cleaned(generic, monkeypatch):
    monkeypatch.setattr(settings, "llm_model", "LLM_MODEL=qwen/qwen3.8-27b")
    monkeypatch.setattr(settings, "llm_api_key", '"LLM_API_KEY=gsk_test"')
    monkeypatch.setattr(settings, "llm_base_url", "LLM_BASE_URL=https://api.groq.com/openai/v1")
    sent = script(monkeypatch, [completion('{"ok": true}')])
    assert llm.model_name() == "qwen/qwen3.8-27b" and llm.label() == "Groq"
    llm.chat_json([{"role": "user", "content": "x"}])
    assert sent[0]["body"]["model"] == "qwen/qwen3.8-27b" and sent[0]["headers"]["authorization"] == "Bearer gsk_test"
    assert sent[0]["url"] == "https://api.groq.com/openai/v1/chat/completions"