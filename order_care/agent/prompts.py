"""Prompt management and loader for the agent — PRD §10, §11."""

import os
from pathlib import Path

DEFAULT_SYSTEM_PROMPT_PATH = (
    Path(__file__).resolve().parent / "prompts" / "system_prompt.md"
)
FALLBACK_SYSTEM_PROMPT = DEFAULT_SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()


def load_system_prompt(path: Path | str | None = None) -> str:
    """Nạp system prompt từ tệp cấu hình bên ngoài hoặc system_prompt.md mặc định."""
    if path is not None:
        target_path = Path(path)
        if not target_path.exists():
            raise FileNotFoundError(f"Tệp system prompt không tồn tại: {target_path}")
        return target_path.read_text(encoding="utf-8").strip()

    env_path = os.getenv("ORDER_CARE_SYSTEM_PROMPT_PATH")
    if env_path:
        target_path = Path(env_path)
        if target_path.exists():
            return target_path.read_text(encoding="utf-8").strip()

    return DEFAULT_SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()
