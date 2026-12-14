from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    llm_provider: str = "openai"
    openai_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    financial_data_api_key: str = ""
    financial_data_base_url: str = "https://www.alphavantage.co/query"
    external_api_timeout_seconds: float = 12.0
    max_tool_retries: int = 1
    max_research_loops: int = 1
    rag_collection: str = "financial_documents"
    rag_persist_directory: str = "data/chroma"
    rag_embedding_model: str = "text-embedding-3-small"
    rag_top_k: int = 4
    mcp_server_command: str = ".venv/bin/python"
    mcp_server_args: str = "-m,financial_data_mcp.server"
    rate_limit_requests: int = 20
    rate_limit_window_seconds: int = 60
    financial_cache_ttl_seconds: int = 300
    knowledge_allowed_directory: str = "knowledge_documents"
    max_document_bytes: int = 2_000_000
    max_document_chunks: int = 500
    max_query_chars: int = 2000


settings = Settings()
