"""Accès unifié au modèle de langage : Ollama (local), OpenRouter ou tout fournisseur compatible OpenAI.

Choix dans backend/.env :
  LLM_PROVIDER=ollama      (défaut, local)
  LLM_PROVIDER=openrouter  + OPENROUTER_API_KEY / OPENROUTER_MODEL
  LLM_PROVIDER=openai      + LLM_BASE_URL / LLM_API_KEY / LLM_MODEL  (Mistral, Groq, Gemini, ...)
OLLAMA_ENABLED est l'interrupteur général (nom historique) : à false, aucun LLM n'est appelé.

Pour les fournisseurs en ligne gratuits, les quotas sont serrés : ce module espace les appels (LLM_MIN_INTERVAL),
réessaie après un 429 court et, si le quota est épuisé, suspend les appels. L'analyse continue alors avec les
méthodes sans LLM (mots-clés, spaCy, embeddings).
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlparse

from app.core.config import settings

_lock = threading.Lock()  # un seul appel LLM à la fois
_last_call = 0.0
_cooldown_until = 0.0
_last_error: str | None = None
_error_expires = 0.0

USER_AGENT = "CVMatchAI/1.0 (analyse de CV; projet pedagogique)"  # Cloudflare (Groq...) refuse le User-Agent par defaut de Python (403, erreur 1010)

_KNOWN_HOSTS = {"api.mistral.ai": "Mistral", "api.groq.com": "Groq", "generativelanguage.googleapis.com": "Google Gemini",
                "openrouter.ai": "OpenRouter", "api.openai.com": "OpenAI", "api.cerebras.ai": "Cerebras", "api.together.xyz": "Together AI"}


@dataclass
class Remote:
    label: str
    base_url: str
    api_key: str
    model: str
    key_var: str
    min_interval: float
    timeout: int
    name_timeout: int
    max_tokens: int
    reasoning: str
    headers: dict

    @property
    def missing(self) -> list[str]:
        prefix = "OPENROUTER" if self.key_var.startswith("OPENROUTER") else "LLM"
        names = ((self.key_var, self.api_key), (f"{prefix}_MODEL", self.model), (f"{prefix}_BASE_URL", self.base_url))
        return [name for name, value in names if not str(value).strip()]


def _clean(value: str, *names: str) -> str:
    """Nettoie une valeur lue dans .env : espaces, guillemets et nom de variable recopié par erreur (LLM_MODEL=LLM_MODEL=...)."""
    text = (value or "").strip().strip("\"'").strip()
    for name in names:
        if text.upper().startswith(name + "="):
            text = text[len(name) + 1:].strip().strip("\"'").strip()
    return text


def provider() -> str:
    value = settings.llm_provider.strip().lower()
    if value == "openrouter":
        return "openrouter"
    if value in {"openai", "openai_compat", "openai-compatible", "compatible"}:
        return "openai"
    return "ollama"


def remote() -> Remote | None:
    """Réglages du fournisseur en ligne actif, ou None si Ollama est utilisé."""
    kind = provider()
    if kind == "openrouter":
        return Remote("OpenRouter", _clean(settings.openrouter_base_url, "OPENROUTER_BASE_URL"), _clean(settings.openrouter_api_key, "OPENROUTER_API_KEY"),
                      _clean(settings.openrouter_model, "OPENROUTER_MODEL"), "OPENROUTER_API_KEY",
                      settings.openrouter_min_interval, settings.openrouter_timeout, settings.openrouter_name_timeout,
                      settings.openrouter_max_tokens, settings.openrouter_reasoning_effort,
                      {"X-Title": "CV Match AI", "HTTP-Referer": settings.frontend_origin})
    if kind == "openai":
        base_url = _clean(settings.llm_base_url, "LLM_BASE_URL")
        host = urlparse(base_url).netloc.lower()
        label = _KNOWN_HOSTS.get(host) or host or "LLM en ligne"
        return Remote(label, base_url, _clean(settings.llm_api_key, "LLM_API_KEY"), _clean(settings.llm_model, "LLM_MODEL"), "LLM_API_KEY",
                      settings.llm_min_interval, settings.llm_timeout, min(settings.llm_timeout, 30),
                      settings.llm_max_tokens, settings.llm_reasoning_effort, {})
    return None


def label() -> str:
    cfg = remote()
    return cfg.label if cfg else "Ollama"


def model_name() -> str:
    cfg = remote()
    return cfg.model if cfg else settings.ollama_model


def enabled() -> bool:
    """Le LLM est-il configuré et autorisé ? (aucun appel réseau)"""
    if not settings.ollama_enabled:
        return False
    cfg = remote()
    return not cfg.missing if cfg else True


def _cooling_down() -> bool:
    return time.time() < _cooldown_until


def ollama_probe(timeout: int = 3) -> dict:
    req = urllib.request.Request(settings.ollama_base_url.rstrip("/") + "/api/tags")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        tags = [m.get("name", "") for m in data.get("models", [])]
        return {"available": True, "model": settings.ollama_model,
                "model_available": any(t == settings.ollama_model or t.startswith(settings.ollama_model + ":") for t in tags), "models": tags}
    except Exception as exc:
        return {"available": False, "model": settings.ollama_model, "model_available": False, "error": str(exc)[:240]}


def available(timeout: int = 3) -> bool:
    """Peut-on lancer un appel LLM maintenant ?"""
    if not enabled():
        return False
    if remote() is not None:
        return not _cooling_down()
    return bool(ollama_probe(timeout).get("model_available"))


def timeout(ollama_seconds: int, remote_seconds: int | None = None) -> int:
    cfg = remote()
    if cfg is None:
        return ollama_seconds
    return remote_seconds or cfg.timeout


def batch_enabled() -> bool:
    """Un seul appel par CV pour toutes les exigences ? (défaut : oui avec un LLM en ligne, non avec Ollama)"""
    mode = settings.llm_batch_mode.strip().lower()
    if mode in {"on", "true", "1", "yes"}:
        return True
    if mode in {"off", "false", "0", "no"}:
        return False
    return remote() is not None


def status(ollama_probe_fn=None) -> dict:
    """État affiché dans l'application. Aucun appel réseau vers un fournisseur en ligne (le statut est interrogé souvent)."""
    cfg = remote()
    if cfg is not None:
        configured = enabled()
        cooling = configured and _cooling_down()
        if not settings.ollama_enabled:
            error = "LLM désactivé (OLLAMA_ENABLED=false)."
        elif cfg.missing:
            error = "Configuration incomplète dans backend/.env : " + ", ".join(cfg.missing) + "."
        else:
            error = _last_error if time.time() < _error_expires else None
        return {"provider": provider(), "label": cfg.label, "enabled": configured, "available": configured and not cooling,
                "model": cfg.model, "model_available": configured, "models": [], "error": error}
    if not settings.ollama_enabled:
        return {"provider": "ollama", "label": "Ollama", "enabled": False, "available": False, "model": settings.ollama_model}
    result = (ollama_probe_fn or ollama_probe)(3)
    result.setdefault("enabled", True)
    result["provider"] = "ollama"
    result["label"] = "Ollama"
    return result


# --------------------------------------------------------------------------- appels


def chat_json(messages: list[dict], *, timeout: int | None = None, temperature: float | None = None,
              max_tokens: int | None = None, num_ctx: int | None = None) -> dict | None:
    """Envoie la conversation et renvoie la réponse JSON (dict), ou None en cas d'échec."""
    cfg = remote()
    try:
        if cfg is not None:
            text = _remote_chat(cfg, messages, timeout or cfg.timeout, temperature, max_tokens)
        else:
            text = _ollama_chat(messages, timeout or settings.ollama_timeout, temperature, max_tokens, num_ctx)
    except Exception as exc:  # réseau, délai dépassé, réponse illisible
        _remember_error(f"{type(exc).__name__}: {str(exc)[:160]}")
        return None
    return _extract_json(text)


def _ollama_chat(messages, timeout, temperature, max_tokens, num_ctx) -> str:
    options: dict = {"num_ctx": num_ctx or settings.ollama_num_ctx}
    if temperature is not None:
        options["temperature"] = temperature
    if max_tokens:
        options["num_predict"] = max_tokens
    payload = {"model": settings.ollama_model, "stream": False, "format": "json", "options": options, "messages": messages}
    req = urllib.request.Request(settings.ollama_base_url.rstrip("/") + "/api/chat", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with _lock, urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8")).get("message", {}).get("content", "")


def _remote_chat(cfg: Remote, messages, timeout, temperature, max_tokens) -> str:
    global _last_call, _cooldown_until
    body: dict = {"model": cfg.model, "messages": messages,
                  # de la marge pour un éventuel mode réflexion : il consomme le même budget que la réponse visible
                  "max_tokens": max(max_tokens or 0, cfg.max_tokens),
                  "response_format": {"type": "json_object"}}
    if temperature is not None:
        body["temperature"] = temperature
    effort = cfg.reasoning.strip().lower()
    if effort:
        if provider() == "openrouter":
            body["reasoning"] = {"effort": effort}
        else:
            body["reasoning_effort"] = effort
    headers = {"Authorization": f"Bearer {cfg.api_key.strip()}", "Content-Type": "application/json", "Accept": "application/json", "User-Agent": USER_AGENT, **cfg.headers}
    url = cfg.base_url.strip().rstrip("/") + "/chat/completions"
    retries, stripped = 0, False
    with _lock:
        while True:
            if _cooling_down():
                return ""
            wait = _last_call + cfg.min_interval - time.time()
            if wait > 0:
                time.sleep(wait)
            _last_call = time.time()
            req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=timeout) as response:
                    data = json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as error:
                detail = _error_detail(error)
                optional = [k for k in ("reasoning", "reasoning_effort", "response_format") if k in body]
                if error.code in (400, 422) and not stripped and optional:
                    for key in optional:  # le fournisseur refuse un paramètre optionnel : nouvel essai sans
                        body.pop(key, None)
                    stripped = True
                    continue
                if error.code == 429:
                    delay = _retry_delay(error)
                    if retries < settings.openrouter_max_retries and (delay is None or delay <= 30):
                        retries += 1
                        time.sleep(delay if delay is not None else 5 * retries)
                        continue
                    pause = min(delay, 86400) if delay else 120
                    _cooldown_until = time.time() + pause
                    _remember_error(f"Quota {cfg.label} atteint (429) : appels suspendus, analyse sans LLM." + (f" {detail}" if detail else ""), ttl=pause)
                    return ""
                if error.code in (401, 402, 403):
                    _cooldown_until = time.time() + 300
                    _remember_error(_describe_http_error(error.code, detail, cfg), ttl=300)
                    return ""
                _remember_error(_describe_http_error(error.code, detail, cfg))
                return ""
            if isinstance(data, dict) and data.get("error"):
                _remember_error(f"{cfg.label} : {str(data['error'])[:200]}")
                return ""
            _remember_error(None)
            return _message_content(data)


def _message_content(data) -> str:
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return ""
    if isinstance(content, list):  # certains fournisseurs renvoient des blocs de texte
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    return content if isinstance(content, str) else ""


def _retry_delay(error: urllib.error.HTTPError) -> float | None:
    """Délai d'attente suggéré par le fournisseur (en secondes), ou None."""
    retry_after = error.headers.get("Retry-After") if error.headers else None
    try:
        if retry_after:
            return max(float(retry_after), 0.0)
    except ValueError:
        pass
    reset = error.headers.get("X-RateLimit-Reset") if error.headers else None
    try:
        if reset:
            value = float(reset)
            if value > 1e11:  # millisecondes depuis 1970
                value /= 1000
            return max(value - time.time(), 0.0) if value > 1e9 else max(value, 0.0)
    except ValueError:
        pass
    return None


def _error_detail(error: urllib.error.HTTPError) -> str:
    """Motif d'erreur renvoyé par le fournisseur, quelle que soit la forme du JSON :
    {"error": {"message": ...}} (OpenAI, OpenRouter), {"message": ..., "code": ...} (Mistral), {"detail": ...} (FastAPI), ou une liste (Gemini)."""
    try:
        text = error.read().decode("utf-8", errors="replace")
    except Exception:
        return ""
    try:
        payload = json.loads(text)
    except ValueError:
        return text.strip()[:120]  # réponse non JSON, par ex. page ou message d'un pare-feu : « error code: 1010 »
    node = payload[0] if isinstance(payload, list) and payload else payload
    if not isinstance(node, dict):
        return ""
    err = node.get("error")
    inner = err if isinstance(err, dict) else {}
    candidates = [inner.get("message"), err if isinstance(err, str) else None, node.get("message"), node.get("detail")]
    message = next((str(c).strip() for c in candidates if isinstance(c, (str, list, dict)) and str(c).strip()), "")
    code = node.get("code") or inner.get("code")
    if message and code and str(code) not in message:
        message += f" (code {code})"
    return message[:240]


def _describe_http_error(code: int, detail: str, cfg: Remote) -> str:
    if code == 403 and "1010" in detail:
        return f"Requête bloquée par le pare-feu de {cfg.label} avant l'API (Cloudflare, erreur 1010) : identité du client refusée."
    meaning = {401: f"Clé API refusée (401) : vérifiez {cfg.key_var}.", 402: "Crédits insuffisants (402).",
               403: "Accès refusé (403)."}.get(code, f"Erreur {cfg.label} {code}.")
    return f"{meaning} {detail}".strip()


def _remember_error(message: str | None, ttl: float = 600.0) -> None:
    """Garde le dernier message d'erreur ; il cesse d'être affiché une fois la suspension (ttl) terminée."""
    global _last_error, _error_expires
    _last_error = message
    _error_expires = time.time() + ttl if message else 0.0


def _extract_json(text: str | None) -> dict | None:
    """Lit un objet JSON, même entouré de blocs ```json, de balises <think> ou de texte parasite."""
    if not text:
        return None
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    try:
        value = json.loads(text)
    except ValueError:
        fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
        candidate = fenced.group(1) if fenced else text
        start, end = candidate.find("{"), candidate.rfind("}")
        if start == -1 or end <= start:
            return None
        try:
            value = json.loads(candidate[start:end + 1])
        except ValueError:
            return None
    return value if isinstance(value, dict) else None