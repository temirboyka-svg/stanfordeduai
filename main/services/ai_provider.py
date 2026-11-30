from dataclasses import dataclass

from django.conf import settings


class AIProviderConfigurationError(Exception):
    pass


@dataclass(frozen=True)
class AIProviderConfig:
    provider: str
    api_key: str
    url: str
    model: str
    max_tokens_parameter: str
    headers: dict


def get_ai_provider_config():
    provider_setting = (
        getattr(settings, "AI_PROVIDER", "auto") or "auto"
    ).strip().lower()
    groq_api_key = (getattr(settings, "GROQ_API_KEY", "") or "").strip()
    openrouter_api_key = (
        getattr(settings, "OPENROUTER_API_KEY", "") or ""
    ).strip()

    if provider_setting == "auto":
        provider = (
            "groq"
            if groq_api_key or openrouter_api_key.startswith("gsk_")
            else "openrouter"
        )
    else:
        provider = provider_setting

    if provider == "groq":
        api_key = groq_api_key or (
            openrouter_api_key
            if provider_setting == "groq" or openrouter_api_key.startswith("gsk_")
            else ""
        )
        model = (
            getattr(
                settings,
                "GROQ_MODEL",
                "openai/gpt-oss-120b",
            )
            or "openai/gpt-oss-120b"
        ).strip()
        if model == "meta-llama/llama-4-scout-17b-16e-instruct":
            model = "openai/gpt-oss-120b"
        return AIProviderConfig(
            provider="groq",
            api_key=api_key,
            url="https://api.groq.com/openai/v1/chat/completions",
            model=model,
            max_tokens_parameter="max_completion_tokens",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
        )

    if provider == "openrouter":
        model = (
            getattr(
                settings,
                "OPENROUTER_MODEL",
                "google/gemini-2.5-flash",
            )
            or "google/gemini-2.5-flash"
        ).strip()
        return AIProviderConfig(
            provider="openrouter",
            api_key=openrouter_api_key,
            url="https://openrouter.ai/api/v1/chat/completions",
            model=model,
            max_tokens_parameter="max_tokens",
            headers={
                "Authorization": f"Bearer {openrouter_api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://stanfordeduai.up.railway.app",
                "X-Title": "Stanford EduAI",
            },
        )

    raise AIProviderConfigurationError(
        "AI_PROVIDER qiymati 'auto', 'groq' yoki 'openrouter' bo‘lishi kerak."
    )
