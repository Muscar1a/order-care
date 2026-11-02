"""Agent package for ReAct orchestration, tools, and limits — PRD §10, §11."""

from order_care.agent.audit import record_turn_audit
from order_care.agent.grounding import verify_grounding
from order_care.agent.orchestrator import AgentOrchestrator
from order_care.agent.prompts import (
    DEFAULT_SYSTEM_PROMPT_PATH,
    FALLBACK_SYSTEM_PROMPT,
    load_system_prompt,
)
from order_care.agent.schemas import (
    MAX_INPUT_TOKENS_PER_TURN,
    MAX_MODEL_CALLS_PER_TURN,
    MAX_OUTPUT_TOKENS_PER_TURN,
    MAX_TOOL_CALLS_PER_TURN,
    MAX_TRANSIENT_RETRIES,
    MAX_TURN_TIMEOUT_SECONDS,
    MAX_USER_MESSAGE_CHARS,
    AgentTurnResult,
    TurnExecutionAudit,
)
from order_care.agent.security import INJECTION_PATTERNS, sanitize_user_input
from order_care.agent.tools import (
    AGENT_TOOLS,
    ALLOWED_TOOL_NAMES,
    TOOLS_YAML_PATH,
    AgentToolExecutor,
    load_tools_from_yaml,
)

__all__ = [
    "AGENT_TOOLS",
    "ALLOWED_TOOL_NAMES",
    "DEFAULT_SYSTEM_PROMPT_PATH",
    "FALLBACK_SYSTEM_PROMPT",
    "INJECTION_PATTERNS",
    "MAX_INPUT_TOKENS_PER_TURN",
    "MAX_MODEL_CALLS_PER_TURN",
    "MAX_OUTPUT_TOKENS_PER_TURN",
    "MAX_TOOL_CALLS_PER_TURN",
    "MAX_TRANSIENT_RETRIES",
    "MAX_TURN_TIMEOUT_SECONDS",
    "MAX_USER_MESSAGE_CHARS",
    "TOOLS_YAML_PATH",
    "AgentOrchestrator",
    "AgentToolExecutor",
    "AgentTurnResult",
    "TurnExecutionAudit",
    "load_system_prompt",
    "load_tools_from_yaml",
    "record_turn_audit",
    "sanitize_user_input",
    "verify_grounding",
]
