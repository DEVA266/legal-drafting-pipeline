"""Configuration and environment loading for the drafting pipeline."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv


def find_repo_root(start: Path | None = None) -> Path:
    """Locate the repository root containing `skeletons/` and `corpus/`."""
    current = (start or Path.cwd()).resolve()
    for candidate in [current, *current.parents]:
        if (candidate / "skeletons").is_dir() and (candidate / "corpus").is_dir():
            return candidate
    # Fallback to package-relative root (src/drafting_pipeline/config.py -> repo root)
    pkg_root = Path(__file__).resolve().parents[2]
    if (pkg_root / "skeletons").is_dir():
        return pkg_root
    return current


def load_env_files(repo_root: Path) -> None:
    """Load `.env` and `env` from the repository root if present."""
    for name in (".env", "env"):
        env_path = repo_root / name
        if env_path.is_file():
            load_dotenv(env_path, override=False)


@dataclass(frozen=True)
class PipelineConfig:
    """Runtime settings for the drafting pipeline."""

    repo_root: Path
    provider: str = "gemini"
    model: str | None = None
    gemini_api_key: str | None = None
    groq_api_key: str | None = None
    temperature: float = 0.1

    @classmethod
    def from_env(
        cls,
        repo_root: Path | None = None,
        provider: str | None = None,
        model: str | None = None,
    ) -> "PipelineConfig":
        root = find_repo_root(repo_root)
        load_env_files(root)

        gemini_key = os.getenv("GEMINI_API_KEY") or None
        groq_key = os.getenv("GROQ_API_KEY") or None

        chosen_provider = (provider or os.getenv("LLM_PROVIDER") or "gemini").lower()
        if chosen_provider == "gemini" and not gemini_key and groq_key:
            chosen_provider = "groq"

        return cls(
            repo_root=root,
            provider=chosen_provider,
            model=model or os.getenv("LLM_MODEL") or None,
            gemini_api_key=gemini_key,
            groq_api_key=groq_key,
        )
