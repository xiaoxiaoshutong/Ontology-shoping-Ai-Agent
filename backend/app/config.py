"""全局配置：从 .env 读取，支持 Qwen / DeepSeek 切换。"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # 运行环境
    env: str = "dev"
    app_name: str = "电商 AI Agent"

    # 数据库（Mock 模式下不实际连接）
    use_mock_data: bool = True
    database_url: str = (
        "postgresql+asyncpg://postgres:postgres@localhost:5432/ecommerce_agent"
    )

    # LLM（OpenAI 兼容接口）
    llm_provider: str = "qwen"
    llm_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    llm_api_key: str = ""
    llm_model: str = "qwen-plus"
    llm_temperature: float = 0.1
    llm_timeout: int = 30

    # 业务规则（建议值，待业务确认）
    return_window_days: int = 7
    refund_auto_approve_limit: float = 1000.0
    handoff_sla_minutes: int = 3

    # WebSocket
    ws_heartbeat_seconds: int = 30


@lru_cache
def get_settings() -> Settings:
    return Settings()
