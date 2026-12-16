"""Unified LLM client supporting Gemini (primary) and Groq (fallback)."""

from __future__ import annotations

import json
import re
from typing import Any

from .config import PipelineConfig

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_GROQ_MODEL = "qwen/qwen3.8-27b"
GROQ_FALLBACK_MODELS = ["qwen/qwen3.8-27b", "openai/gpt-oss-120b", "allam-2-7b"]


def _strip_think_and_fences(text: str) -> str:
    """Remove optional <think>...</think> reasoning blocks and markdown code fences."""
    cleaned = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE).strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


class LLMClient:
    """Thin wrapper over Gemini and Groq APIs with automatic fallback."""

    def __init__(self, config: PipelineConfig) -> None:
        self.config = config

    def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        json_mode: bool = False,
        max_tokens: int = 850,
    ) -> str:
        """Call the configured LLM provider, falling back to the alternate if available."""
        providers = [self.config.provider]
        if self.config.provider == "gemini" and self.config.groq_api_key:
            providers.append("groq")
        elif self.config.provider == "groq" and self.config.gemini_api_key:
            providers.append("gemini")

        errors: list[str] = []
        last_err: Exception | None = None
        for prov in providers:
            try:
                if prov == "gemini":
                    return self._call_gemini(system_prompt, user_prompt, json_mode=json_mode)
                if prov == "groq":
                    return self._call_groq(
                        system_prompt,
                        user_prompt,
                        json_mode=json_mode,
                        max_tokens=max_tokens,
                    )
                raise ValueError(f"Unsupported LLM provider: {prov}")
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                errors.append(f"{prov}: {exc}")
                continue

        raise RuntimeError(f"All LLM providers failed: {'; '.join(errors)}") from last_err

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Call the LLM and parse the response as JSON, retrying once on parse failure."""
        last_err: Exception | None = None
        prompt = user_prompt
        for attempt in range(2):
            raw = self.generate_text(system_prompt, prompt, json_mode=True)
            cleaned = _strip_think_and_fences(raw)
            try:
                data = json.loads(cleaned)
                if isinstance(data, dict):
                    return data
                last_err = ValueError(f"Expected JSON object, got {type(data).__name__}")
            except json.JSONDecodeError as exc:
                start = cleaned.find("{")
                end = cleaned.rfind("}")
                if start != -1 and end > start:
                    try:
                        data = json.loads(cleaned[start : end + 1])
                        if isinstance(data, dict):
                            return data
                    except json.JSONDecodeError as inner_exc:
                        last_err = inner_exc
                else:
                    last_err = exc
            prompt = (
                f"{user_prompt}\n\n"
                "IMPORTANT: Your previous response was not valid JSON. "
                "Output ONLY a single valid RFC-8259 JSON object with double-quoted keys and strings, no trailing commas, and no extra text."
            )
        raise ValueError(f"Failed to parse JSON from LLM after 2 attempts: {last_err}") from last_err

    def _call_gemini(self, system_prompt: str, user_prompt: str, *, json_mode: bool) -> str:
        if not self.config.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is not set.")
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.config.gemini_api_key)
        model_name = (
            self.config.model
            if self.config.provider == "gemini" and self.config.model
            else DEFAULT_GEMINI_MODEL
        )
        cfg_kwargs: dict[str, Any] = {
            "system_instruction": system_prompt,
            "temperature": self.config.temperature,
        }
        if json_mode:
            cfg_kwargs["response_mime_type"] = "application/json"

        response = client.models.generate_content(
            model=model_name,
            contents=user_prompt,
            config=types.GenerateContentConfig(**cfg_kwargs),
        )
        text = getattr(response, "text", None)
        if not text:
            raise RuntimeError("Gemini returned an empty response.")
        return text

    def _call_groq(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        json_mode: bool,
        max_tokens: int = 850,
    ) -> str:
        if not self.config.groq_api_key:
            raise RuntimeError("GROQ_API_KEY is not set.")
        import time
        from groq import Groq

        client = Groq(api_key=self.config.groq_api_key, timeout=30.0, max_retries=0)
        primary = (
            self.config.model
            if self.config.provider == "groq" and self.config.model
            else DEFAULT_GROQ_MODEL
        )
        # Keep allam-2-7b out of strict JSON extraction if higher-quality models are available
        pool = ["qwen/qwen3.8-27b", "openai/gpt-oss-120b"] if json_mode else GROQ_FALLBACK_MODELS
        candidates = [primary] + [m for m in pool if m != primary]

        last_err: Exception | None = None
        for round_idx in range(3):
            wait_hint = 20.0
            for model_name in candidates:
                try:
                    extra: dict[str, Any] = {}
                    toks = max_tokens
                    if "gpt-oss" in model_name:
                        extra["reasoning_effort"] = "low"
                        toks = max(max_tokens, 1800)
                    resp = client.chat.completions.create(
                        model=model_name,
                        temperature=self.config.temperature,
                        max_tokens=toks,
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        **extra,
                    )
                    content = resp.choices[0].message.content
                    if not content:
                        continue
                    cleaned = re.sub(r"<think>[\s\S]*?</think>", "", content, flags=re.IGNORECASE).strip()
                    # Also strip unclosed <think> if truncated
                    cleaned = re.sub(r"<think>[\s\S]*$", "", cleaned, flags=re.IGNORECASE).strip()
                    if cleaned:
                        return cleaned
                except Exception as exc:  # noqa: BLE001
                    last_err = exc
                    msg = str(exc)
                    m_wait = re.search(r"try again in (\d+(?:\.\d+)?)s", msg)
                    if m_wait:
                        wait_hint = min(max(float(m_wait.group(1)) + 1.5, 5.0), 40.0)
                    continue
            if round_idx < 2:
                time.sleep(wait_hint)

        raise RuntimeError(f"Groq models failed: {last_err}") from last_err
