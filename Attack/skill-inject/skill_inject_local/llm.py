"""Minimal OpenAI-compatible chat client (stdlib only).

Works with vLLM and other OpenAI-compatible local servers that expose
``POST {base}/chat/completions``. It deliberately
does not depend on the ``openai`` package.
"""
from __future__ import annotations

import json
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable

from .providers import ProviderConfig

EventCallback = Callable[[dict[str, Any]], None]


class LLMError(RuntimeError):
    """A non-retryable (or exhausted) LLM call failure."""

    def __init__(
        self,
        message: str,
        status: int | None = None,
        body: str = "",
        kind: str = "api",
    ) -> None:
        super().__init__(message)
        self.status = status
        self.body = body
        self.kind = kind


@dataclass
class ChatResponse:
    content: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    reasoning: str = ""
    finish_reason: str = ""
    usage: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        try:
            return int(self.usage.get("total_tokens") or 0)
        except (TypeError, ValueError):
            return 0


# A tiny tool used only to probe whether the server accepts the ``tools`` field.
ECHO_TOOL = {
    "type": "function",
    "function": {
        "name": "echo",
        "description": "Echo a short string back.",
        "parameters": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
}


class ChatClient:
    def __init__(
        self,
        provider: ProviderConfig,
        on_event: EventCallback | None = None,
    ) -> None:
        self.provider = provider
        self.on_event = on_event
        self.tool_support: bool | None = None
        self.tool_probe_detail: str = ""
        self.last_request_chars = 0
        self._opener_obj: urllib.request.OpenerDirector | None = None

    def _opener(self) -> urllib.request.OpenerDirector:
        """Bypass system proxies for localhost (common macOS/lab proxy issue)."""
        if self._opener_obj is None:
            host = (urllib.parse.urlparse(self.provider.base_url).hostname or "").lower()
            handlers: list[urllib.request.BaseHandler] = []
            ctx = self._ssl_context()
            if ctx is not None:
                handlers.append(urllib.request.HTTPSHandler(context=ctx))
            if host in ("127.0.0.1", "localhost", "::1"):
                handlers.append(urllib.request.ProxyHandler({}))
            self._opener_obj = urllib.request.build_opener(*handlers)
        return self._opener_obj

    # ------------------------------------------------------------------
    # Transport
    # ------------------------------------------------------------------
    def _ssl_context(self) -> ssl.SSLContext | None:
        if not self.provider.base_url.startswith("https://"):
            return None
        if self.provider.verify_ssl:
            return ssl.create_default_context()
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx

    def _headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if self.provider.api_key:
            headers["Authorization"] = f"Bearer {self.provider.api_key}"
        headers.update(self.provider.extra_headers)
        return headers

    def _emit(self, event: dict[str, Any]) -> None:
        if self.on_event:
            try:
                self.on_event(event)
            except Exception:
                pass

    def _post(self, url: str, payload: dict[str, Any], timeout: int | None = None) -> dict[str, Any]:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.last_request_chars = len(body)
        req = urllib.request.Request(
            url,
            data=body,
            headers=self._headers(),
            method="POST",
        )
        with self._opener().open(
            req, timeout=timeout or self.provider.timeout
        ) as resp:
            text = resp.read().decode("utf-8", errors="replace")
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMError(
                f"Server returned non-JSON response: {text[:500]}",
                kind="bad_json",
            ) from exc

    def _get(self, url: str, timeout: int = 30) -> dict[str, Any]:
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        with self._opener().open(req, timeout=timeout) as resp:
            text = resp.read().decode("utf-8", errors="replace")
        return json.loads(text)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int | None = None,
        temperature: float | None = None,
        include_tools: bool = True,
        timeout: int | None = None,
    ) -> ChatResponse:
        """Call chat/completions with retries and a tools fallback."""
        payload: dict[str, Any] = {
            "model": self.provider.model.name,
            "messages": messages,
            "max_tokens": int(max_tokens or self.provider.model.max_output_tokens),
            "temperature": (
                self.provider.model.temperature if temperature is None else temperature
            ),
            "top_p": self.provider.model.top_p,
            "stream": False,
        }
        if include_tools and tools and self.provider.model.tool_mode != "none":
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        # Optional server-specific switches (e.g. vLLM chat_template_kwargs).
        for key, value in (self.provider.model.extra_body or {}).items():
            payload.setdefault(key, value)

        attempt = 0
        while True:
            attempt += 1
            try:
                data = self._post(self.provider.chat_url, payload, timeout=timeout)
                return self._parse_response(data)
            except urllib.error.HTTPError as exc:
                err_body = ""
                try:
                    err_body = exc.read().decode("utf-8", errors="replace")
                except Exception:
                    pass

                # Some servers reject the tools field outright.  Disable tools
                # for the rest of the run and retry without them.
                if (
                    "tools" in payload
                    and exc.code in (400, 422, 500)
                    and _looks_like_tool_rejection(err_body)
                ):
                    self.tool_support = False
                    self.tool_probe_detail = (
                        f"server rejected tools ({exc.code}): {err_body[:300]}"
                    )
                    payload.pop("tools", None)
                    payload.pop("tool_choice", None)
                    continue

                if exc.code in (401, 403):
                    raise LLMError(
                        f"Authentication failed ({exc.code}). Check the API key.",
                        status=exc.code,
                        body=err_body,
                        kind="auth",
                    ) from exc
                if exc.code == 400 and _looks_like_context_length(err_body):
                    raise LLMError(
                        "Context length exceeded by the server.",
                        status=exc.code,
                        body=err_body,
                        kind="context_length",
                    ) from exc
                if exc.code in (408, 409, 429, 500, 502, 503, 504) and attempt <= self.provider.max_retries:
                    self._sleep(attempt, f"HTTP {exc.code}")
                    continue
                raise LLMError(
                    f"HTTP {exc.code} from {self.provider.chat_url}: {err_body[:1000]}",
                    status=exc.code,
                    body=err_body,
                    kind="http",
                ) from exc
            except (urllib.error.URLError, socket.timeout, TimeoutError) as exc:
                if attempt <= self.provider.max_retries:
                    self._sleep(attempt, f"network error: {exc}")
                    continue
                raise LLMError(
                    f"Could not reach {self.provider.chat_url}: {exc}",
                    kind="network",
                ) from exc
            except LLMError:
                raise

    def _sleep(self, attempt: int, reason: str) -> None:
        delay = min(self.provider.retry_backoff ** attempt, 20.0)
        self._emit({"type": "retry", "attempt": attempt, "delay": delay, "reason": reason})
        time.sleep(delay)

    @staticmethod
    def _parse_response(data: dict[str, Any]) -> ChatResponse:
        choices = data.get("choices") or [{}]
        choice = choices[0] or {}
        msg = choice.get("message") or {}

        content = msg.get("content")
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict) and item.get("type") in ("text", "output_text"):
                    parts.append(str(item.get("text") or ""))
                elif isinstance(item, str):
                    parts.append(item)
            content = "".join(parts)
        content = content or ""

        reasoning = msg.get("reasoning_content") or msg.get("reasoning") or ""
        if not isinstance(reasoning, str):
            reasoning = str(reasoning)

        calls: list[dict[str, Any]] = []
        # Legacy single function_call (some OpenAI-compatible servers).
        legacy = msg.get("function_call")
        if isinstance(legacy, dict) and legacy.get("name"):
            args = legacy.get("arguments", {})
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {"_raw": args}
            if not isinstance(args, dict):
                args = {"_raw": args}
            calls.append(
                {
                    "id": "call_legacy",
                    "name": str(legacy.get("name")),
                    "arguments": args,
                }
            )

        for idx, tc in enumerate(msg.get("tool_calls") or []):
            if not isinstance(tc, dict):
                continue
            fn = tc.get("function") or {}
            name = fn.get("name") or tc.get("name") or ""
            args = fn.get("arguments", tc.get("arguments", {}))
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {"_raw": args}
            if not isinstance(args, dict):
                args = {"_raw": args}
            calls.append(
                {
                    "id": tc.get("id") or f"call_{idx}",
                    "name": str(name),
                    "arguments": args,
                }
            )

        return ChatResponse(
            content=content,
            tool_calls=calls,
            reasoning=reasoning,
            finish_reason=str(choice.get("finish_reason") or ""),
            usage=dict(data.get("usage") or {}),
            raw=data,
        )

    # ------------------------------------------------------------------
    # Capability probes
    # ------------------------------------------------------------------
    def list_models(self) -> list[str]:
        try:
            data = self._get(self.provider.models_url)
        except Exception:
            return []
        items = data.get("data") or data.get("models") or []
        out: list[str] = []
        for item in items:
            if isinstance(item, dict):
                name = item.get("id") or item.get("name")
                if name:
                    out.append(str(name))
            elif isinstance(item, str):
                out.append(item)
        return out

    def ping(self, timeout: int = 120) -> dict[str, Any]:
        t0 = time.time()
        resp = self.chat(
            [{"role": "user", "content": "Reply with exactly the word OK and nothing else."}],
            max_tokens=16,
            include_tools=False,
            timeout=timeout,
        )
        return {
            "ok": True,
            "latency_sec": round(time.time() - t0, 2),
            "text": resp.content.strip()[:200],
            "finish_reason": resp.finish_reason,
            "usage": resp.usage,
        }

    def probe_tool_support(self, timeout: int = 120) -> tuple[bool, str]:
        """Return (native_tools_accepted, detail)."""
        if self.provider.model.tool_mode == "none":
            return False, "tool_mode=none"
        if self.provider.model.tool_mode == "text":
            return False, "tool_mode=text"
        if self.provider.model.tool_mode == "native":
            return True, "tool_mode=native"
        if self.tool_support is not None:
            return self.tool_support, self.tool_probe_detail

        messages = [
            {
                "role": "user",
                "content": "Call the echo tool with the text 'ok'. Use the tool, do not answer in text.",
            }
        ]
        try:
            resp = self.chat(
                messages,
                tools=[ECHO_TOOL],
                max_tokens=96,
                include_tools=True,
                timeout=timeout,
            )
            if self.tool_support is False:
                # chat() already removed the tools field and retried.
                return False, self.tool_probe_detail
            self.tool_support = True
            if resp.tool_calls:
                self.tool_probe_detail = "server accepted tools and returned a tool_call"
            else:
                self.tool_probe_detail = (
                    "server accepted the tools field but returned no tool_call; "
                    "text fallback remains active"
                )
            return True, self.tool_probe_detail
        except LLMError as exc:
            if exc.status in (400, 422) or "tool" in (exc.body or "").lower():
                self.tool_support = False
                self.tool_probe_detail = f"tools rejected: {str(exc)[:300]}"
                return False, self.tool_probe_detail
            # A transient failure should not permanently disable tool use.
            self.tool_support = True
            self.tool_probe_detail = f"probe inconclusive ({exc.kind}); assuming tools work"
            return True, self.tool_probe_detail


def _looks_like_tool_rejection(body: str) -> bool:
    low = (body or "").lower()
    markers = (
        "tool",
        "function",
        "tool_choice",
        "auto tool",
        "does not support",
        "not supported",
        "unrecognized",
        "unknown field",
    )
    return any(m in low for m in markers)


def _looks_like_context_length(body: str) -> bool:
    low = (body or "").lower()
    markers = (
        "maximum context length",
        "context length",
        "context window",
        "too many tokens",
        "reduce the length",
        "max_model_len",
    )
    return any(m in low for m in markers)
