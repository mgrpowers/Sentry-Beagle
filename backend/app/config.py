from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TAXCHECKER_", extra="ignore")

    data_dir: Path = Path("data")
    database_url: str = "sqlite:///./data/taxchecker.db"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_reasoning_model: str = "qwen2.5:14b-instruct"
    ollama_vision_model: str = "qwen2.5vl:7b"
    ollama_classify_model: str = "llama3.1:8b"
    strict_offline: bool = False
    extraction_low_confidence_threshold: float = 0.35
    reconcile_tolerance_dollars: float = 1.0
    default_state_code: str = "CA"  # pluggable state rule pack


settings = Settings()
