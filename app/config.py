from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_api_version: str = "2024-10-21"
    azure_openai_deployment: str = ""
    azure_openai_temperature: float = 0.0
    mcp_server_url: str = "http://localhost:8091/mcp"
    request_timeout_seconds: float = 20.0
    max_tool_iterations: int = 8

    loan_service_url: str = "http://localhost:8081"
    credit_risk_service_url: str = "http://localhost:8082"
    rwa_service_url: str = "http://localhost:8083"
    collateral_service_url: str = "http://localhost:8084"
    customer_service_url: str = "http://localhost:8085"
    capital_policy_service_url: str = "http://localhost:8086"

settings = Settings()
