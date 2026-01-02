from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from django.conf import settings

if TYPE_CHECKING:
    from pydantic_ai.models import Model


@dataclass(frozen=True, slots=True)
class PydanticAIModelSpec:
    provider: str  # internal provider id, e.g. "openai" or "anthropic"
    model_name: str
    label: str  # e.g. "OpenAI:fast"


_PROVIDER_IDS: dict[str, str] = {
    "OpenAI": "openai",
    "Anthropic": "anthropic",
}


def _get_supported_ai_models() -> dict[str, dict[str, str]] | None:
    raw = getattr(settings, "SUPPORTED_AI_MODELS", None)
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("SUPPORTED_AI_MODELS must be a dict like {'OpenAI': {'fast': 'gpt-4o-mini'}}.")
    return raw


def _default_provider_and_tier(supported: dict[str, dict[str, str]]) -> tuple[str, str]:
    default = getattr(settings, "DEFAULT_AI_MODEL", None)
    if default is not None:
        if not isinstance(default, dict):
            raise ValueError("DEFAULT_AI_MODEL must be a dict like {'provider': 'OpenAI', 'tier': 'fast'}.")
        provider = default.get("provider")
        tier = default.get("tier")
        if not provider or not tier:
            raise ValueError("DEFAULT_AI_MODEL must include 'provider' and 'tier'.")
        return provider, tier

    provider = next(iter(supported.keys()), None)
    if provider is None:
        raise ValueError("SUPPORTED_AI_MODELS is empty.")
    tiers = supported.get(provider)
    if not isinstance(tiers, dict) or not tiers:
        raise ValueError(f"SUPPORTED_AI_MODELS[{provider!r}] must be a non-empty dict of tiers.")
    tier = next(iter(tiers.keys()))
    return provider, tier


def _resolve_model_from_settings(*, provider: str | None, tier: str | None) -> PydanticAIModelSpec:
    supported = _get_supported_ai_models()
    if supported is None:
        raise ValueError("SUPPORTED_AI_MODELS is not configured.")

    chosen_provider, chosen_tier = _default_provider_and_tier(supported)
    if provider is not None:
        chosen_provider = provider
    if tier is not None:
        chosen_tier = tier

    provider_tiers = supported.get(chosen_provider)
    if not isinstance(provider_tiers, dict):
        raise ValueError(f"Unsupported provider {chosen_provider!r}.")

    model_name = provider_tiers.get(chosen_tier)
    if not model_name:
        raise ValueError(f"Unsupported tier {chosen_tier!r} for provider {chosen_provider!r}.")

    provider_id = _PROVIDER_IDS.get(chosen_provider)
    if not provider_id:
        raise ValueError(f"Unsupported provider {chosen_provider!r}. Add it to _PROVIDER_IDS.")

    return PydanticAIModelSpec(provider=provider_id, model_name=model_name, label=f"{chosen_provider}:{chosen_tier}")


def build_model(*, provider: str | None = None, tier: str | None = None) -> Model:
    from pydantic_ai.models import Model

    cfg = _resolve_model_from_settings(provider=provider, tier=tier)

    if cfg.provider == "openai":
        from pydantic_ai.models.openai import OpenAIModel

        return OpenAIModel(cfg.model_name)

    if cfg.provider == "anthropic":
        from pydantic_ai.models.anthropic import AnthropicModel

        return AnthropicModel(cfg.model_name)

    raise ValueError(f"Unsupported provider: {cfg.provider!r}")
