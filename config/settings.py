"""
Centralized configuration management for the Voice Scheduling Agent.
Loads settings from environment variables and .env files.
"""

import os
import logging
from dataclasses import dataclass, field
from typing import Optional, List
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logger = logging.getLogger(__name__)

# Project root directory
PROJECT_ROOT = Path(__file__).parent.parent.resolve()


@dataclass
class LLMConfig:
    """LLM service configuration."""
    provider: str = "openai"  # "openai" or "anthropic"
    model: str = "gpt-4o"
    api_key: str = ""
    max_tokens: int = 4096
    temperature: float = 0.7
    max_tool_rounds: int = 5  # Max agentic reasoning loops

    def __post_init__(self):
        if self.provider == "openai":
            self.api_key = self.api_key or os.getenv("OPENAI_API_KEY", "")
        elif self.provider == "anthropic":
            self.api_key = self.api_key or os.getenv("ANTHROPIC_API_KEY", "")


@dataclass
class STTConfig:
    """Speech-to-Text configuration."""
    model_size: str = "base"
    device: str = "cpu"
    compute_type: str = "int8"
    language: Optional[str] = None
    download_root: str = str(PROJECT_ROOT / "models" / "whisper")


@dataclass
class TTSConfig:
    """Text-to-Speech configuration."""
    model_path: Optional[str] = None
    piper_executable: str = "piper"
    models_dir: str = str(PROJECT_ROOT / "models" / "piper")
    length_scale: float = 1.0


@dataclass
class CalendarConfig:
    """Google Calendar configuration."""
    credentials_path: Optional[str] = None
    token_path: str = "token.pickle"
    calendar_id: str = "primary"

    def __post_init__(self):
        self.credentials_path = self.credentials_path or os.getenv("GOOGLE_CREDENTIALS_PATH")


@dataclass
class AgentConfig:
    """Agentic AI configuration."""
    max_reasoning_steps: int = 10
    max_tool_calls_per_step: int = 3
    enable_memory: bool = True
    memory_max_events: int = 1000
    memory_persistence_path: str = str(PROJECT_ROOT / "data" / "memory.json")
    enable_conflict_detection: bool = True
    enable_smart_suggestions: bool = True
    planning_enabled: bool = True
    verbose_reasoning: bool = True  # Show reasoning in UI


@dataclass
class MCPConfig:
    """Model Context Protocol server configuration."""
    enabled: bool = True
    host: str = "localhost"
    port: int = 8080
    server_name: str = "voice-scheduling-agent"
    server_version: str = "1.0.0"


@dataclass
class Settings:
    """Main settings container."""
    llm: LLMConfig = field(default_factory=LLMConfig)
    stt: STTConfig = field(default_factory=STTConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)
    calendar: CalendarConfig = field(default_factory=CalendarConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    mcp: MCPConfig = field(default_factory=MCPConfig)

    # App settings
    app_name: str = "Voice Scheduling Agent"
    log_level: str = "INFO"
    output_dir: str = str(PROJECT_ROOT / "output")
    data_dir: str = str(PROJECT_ROOT / "data")

    def __post_init__(self):
        """Create required directories."""
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(self.data_dir, exist_ok=True)
        os.makedirs(self.stt.download_root, exist_ok=True)
        os.makedirs(self.tts.models_dir, exist_ok=True)

        # Set log level
        logging.basicConfig(level=getattr(logging, self.log_level.upper(), logging.INFO))


# Singleton
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get or create the global settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
