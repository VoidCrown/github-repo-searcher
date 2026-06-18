"""从环境变量加载应用配置"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings.

    All values can be overridden via environment variables or .env file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM
    llm_provider: str = "deepseek"
    llm_model: str = "deepseek-v4-flash"
    llm_api_key: str = ""
    llm_api_base: str = "https://api.deepseek.com"
    llm_max_tokens: int = 4096
    llm_temperature: float = 0.3

    # Github
    github_token: str = ""

    # Application
    log_level: str = "INFO"
    max_search_results: int = 20

    @property
    def litellm_model(self) -> str:
        """Build the LiteLLM model identifier.

        For DeepSeek, LiteLLM expects: openai/deepseek-chat
        because DeepSeek API is OpenAI-compatible.
        """
        provider_map = {
            "deepseek": "openai/deepseek-chat",
            "openai": "openai/gpt-4o",
            "anthropic": "anthropic/claude-sonnet-4-6",
        }
        return provider_map.get(self.llm_provider, f"openai/{self.llm_model}")


# 全局单例 settings 对象
settings = Settings()
