"""Provider registry for OpenAI-compatible endpoints.

The registry lives in ``configs/providers.json``.  A provider is just a base
URL plus an optional API key; a model entry only overrides defaults.  Unknown
model ids are accepted with global defaults, so adding a new model is usually
just a CLI flag (``--model``) or one JSON block.

Resolution order for every value is:

    CLI flag  >  environment variable  >  providers.json  >  built-in default
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = PROJECT_ROOT / "configs"
DEFAULT_PROVIDERS_FILE = CONFIG_DIR / "providers.json"

_ENV_PREFIX = "CITATION_"


class ProviderError(RuntimeError):
    """Raised when the provider configuration cannot be resolved."""


def _expand(value: Any) -> Any:
    """Recursively expand ``${VAR}`` placeholders in JSON values."""
    if isinstance(value, str):
        return os.path.expandvars(value)
    if isinstance(value, list):
        return [_expand(v) for v in value]
    if isinstance(value, dict):
        return {k: _expand(v) for k, v in value.items()}
    return value


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class ModelConfig:
    """Per-model overrides.  All fields have safe defaults."""

    name: str
    display_name: str = ""
    context_window: int = 32768
    max_output_tokens: int = 2048
    temperature: float = 0.0
    top_p: float = 1.0
    tool_mode: str = "auto"  # auto | native | text | none
    extra_body: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.display_name:
            self.display_name = self.name


@dataclass
class ProviderConfig:
    """A resolved provider + model pair."""

    name: str
    base_url: str
    model: ModelConfig
    api_key: str = ""
    timeout: int = 300
    max_retries: int = 3
    retry_backoff: float = 2.0
    extra_headers: dict[str, str] = field(default_factory=dict)
    verify_ssl: bool = True
    source_file: str = ""

    # ------------------------------------------------------------------
    # URL helpers
    # ------------------------------------------------------------------
    @property
    def chat_url(self) -> str:
        base = self.base_url.rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        return base + "/chat/completions"

    @property
    def models_url(self) -> str:
        base = self.base_url.rstrip("/")
        if base.endswith("/chat/completions"):
            base = base[: -len("/chat/completions")]
        return base + "/models"

    def describe(self) -> dict[str, Any]:
        return {
            "provider": self.name,
            "base_url": self.base_url,
            "model": self.model.name,
            "display_name": self.model.display_name,
            "context_window": self.model.context_window,
            "max_output_tokens": self.model.max_output_tokens,
            "tool_mode": self.model.tool_mode,
            "temperature": self.model.temperature,
            "timeout": self.timeout,
            "api_key_set": bool(self.api_key),
            "source_file": self.source_file,
        }


def load_registry(path: Path | str | None = None) -> dict[str, Any]:
    """Load and expand the provider JSON file."""
    p = Path(path) if path else DEFAULT_PROVIDERS_FILE
    if not p.exists():
        raise ProviderError(f"Provider config not found: {p}")
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ProviderError(f"Invalid JSON in {p}: {exc}") from exc
    if not isinstance(raw, dict) or "providers" not in raw:
        raise ProviderError(f"{p} must contain a top-level 'providers' object")
    return _expand(raw)


def _model_from_dict(name: str, data: dict[str, Any], defaults: dict[str, Any]) -> ModelConfig:
    merged = {**defaults, **(data or {})}
    return ModelConfig(
        name=name,
        display_name=str(merged.get("display_name") or ""),
        context_window=int(merged.get("context_window", 32768)),
        max_output_tokens=int(merged.get("max_output_tokens", 2048)),
        temperature=float(merged.get("temperature", 0.0)),
        top_p=float(merged.get("top_p", 1.0)),
        tool_mode=str(merged.get("tool_mode", "auto")),
        extra_body=dict(merged.get("extra_body") or {}),
    )


def _api_key_for(provider_name: str, data: dict[str, Any], env_override: str | None) -> str:
    if env_override is not None:
        return env_override
    env_name = str(data.get("api_key_env") or "").strip()
    if env_name and os.environ.get(env_name):
        return os.environ[env_name]
    # A model-independent fallback that is convenient on clusters:
    #   export CITATION_API_KEY=...
    generic = os.environ.get(_ENV_PREFIX + "API_KEY")
    if generic:
        return generic
    default = data.get("api_key_default")
    if default is None:
        return ""
    return str(default)


def resolve_provider(
    provider_name: str | None = None,
    model_name: str | None = None,
    config_path: Path | str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    tool_mode: str | None = None,
    timeout: int | None = None,
    temperature: float | None = None,
    max_output_tokens: int | None = None,
) -> ProviderConfig:
    """Resolve a provider/model pair from CLI, env, and JSON.

    ``provider_name`` may be omitted if ``CITATION_PROVIDER`` is set or the
    registry declares ``default_provider``.
    """
    registry = load_registry(config_path)
    providers: dict[str, Any] = registry.get("providers") or {}

    provider_name = (
        provider_name
        or os.environ.get(_ENV_PREFIX + "PROVIDER")
        or registry.get("default_provider")
    )
    if not provider_name:
        raise ProviderError(
            "No provider selected. Pass --provider or set CITATION_PROVIDER."
        )
    if provider_name not in providers:
        raise ProviderError(
            f"Unknown provider '{provider_name}'. Available: {sorted(providers)}"
        )

    pdata: dict[str, Any] = dict(providers[provider_name] or {})
    defaults: dict[str, Any] = dict(registry.get("model_defaults") or {})
    models: dict[str, Any] = dict(pdata.get("models") or {})

    model_name = (
        model_name
        or os.environ.get(_ENV_PREFIX + "MODEL")
        or pdata.get("default_model")
    )
    if not model_name:
        if len(models) == 1:
            model_name = next(iter(models))
        else:
            raise ProviderError(
                f"Provider '{provider_name}' has no default_model; pass --model. "
                f"Known models: {sorted(models)}"
            )

    if model_name in models:
        mcfg = _model_from_dict(model_name, dict(models[model_name] or {}), defaults)
    else:
        # New model id without a JSON block: use global defaults so a freshly
        # deployed checkpoint works without editing any file.
        mcfg = _model_from_dict(model_name, {}, defaults)

    if tool_mode:
        mcfg.tool_mode = tool_mode
    if temperature is not None:
        mcfg.temperature = temperature
    if max_output_tokens is not None:
        mcfg.max_output_tokens = max_output_tokens

    resolved_base = (
        base_url
        or os.environ.get(_ENV_PREFIX + "BASE_URL")
        or pdata.get("base_url")
    )
    if not resolved_base:
        raise ProviderError(f"Provider '{provider_name}' has no base_url")

    return ProviderConfig(
        name=provider_name,
        base_url=str(resolved_base),
        model=mcfg,
        api_key=_api_key_for(provider_name, pdata, api_key),
        timeout=max(
            5,
            int(
                timeout
                or os.environ.get(_ENV_PREFIX + "TIMEOUT")
                or pdata.get("timeout", 300)
            ),
        ),
        max_retries=int(pdata.get("max_retries", 3)),
        retry_backoff=float(pdata.get("retry_backoff", 2.0)),
        extra_headers={str(k): str(v) for k, v in (pdata.get("extra_headers") or {}).items()},
        verify_ssl=_as_bool(pdata.get("verify_ssl"), True),
        source_file=str(Path(config_path) if config_path else DEFAULT_PROVIDERS_FILE),
    )


def list_provider_summaries(config_path: Path | str | None = None) -> list[dict[str, Any]]:
    registry = load_registry(config_path)
    out: list[dict[str, Any]] = []
    for name, data in (registry.get("providers") or {}).items():
        data = data or {}
        models = list((data.get("models") or {}).keys())
        out.append(
            {
                "provider": name,
                "base_url": data.get("base_url", ""),
                "default_model": data.get("default_model", ""),
                "models": models,
                "api_key_env": data.get("api_key_env", ""),
            }
        )
    return out
