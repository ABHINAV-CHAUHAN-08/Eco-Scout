import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv(override=True)
# Support both old (deprecated) and new env var name
_use_vertexai = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "False")
os.environ.setdefault("GOOGLE_GENAI_USE_ENTERPRISE", _use_vertexai)
os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", _use_vertexai)  # keep for older ADK

@dataclass
class AgentConfig:
    # Reads model from environment GEMINI_MODEL. Default gemini-2.5-flash (the 1.5 family is retired and returns 404). Use gemini-2.5-flash-lite for tighter free-tier quota.
    model: str = os.getenv("LLM_MODEL", os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))
    mcp_server_port: int = 8090
    max_iterations: int = 3
    pii_redaction_enabled: bool = True
    injection_detection_enabled: bool = True

config = AgentConfig()
