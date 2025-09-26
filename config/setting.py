from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # App Info
    APP_ENV: str
    APP_NAME: str
    APP_VERSION: str
    
    # App Config
    SCHEDULER_TIMEZONE: str
    LIMIT_ALEMBIC_SCOPE: int = 0
    ENABLE_CRONJOB: int = 0
    
    # Docker
    DOCKER_CONTAINER_NAME: str
    DOCKER_PORTS: str
    DOCKER_WORKER_COUNT: int

    # Security
    JWT_HS_SECRET: str
    JWT_RS_PRIVATE_KEY: str
    JWT_RS_PUBLIC_KEY: str
    SIGNATURE_SECRET: str
    SIGNATURE_TIMEOUT: int
    ALLOWED_ORIGINS: str = "http://localhost:8080"
    ALLOWED_JWT: str 
    
    # Redis (General & Ratelimit)
    REDIS_RATELIMIT_HOST: str
    REDIS_RATELIMIT_PORT: int
    REDIS_RATELIMIT_DB: int
    REDIS_HOST: str
    REDIS_PORT: int
    REDIS_DB: int
    REDIS_PASSWORD: str
    REDIS_USERNAME: str
    REDIS_EXPIRES_SEC: int
    
    # Database
    DB_USER: str
    DB_PASSWORD: str
    DB_HOST: str
    DB_PORT: int
    DB_NAME: str

    # Typesense
    TYPESENSE_API_KEY: str
    TYPESENSE_HOST: str
    TYPESENSE_PORT: str
    TYPESENSE_PROTOCOL: str
    TYPESENSE_PATH: str = ""    

    # MongoDB
    MONGODB_URL: str = "mongodb://localhost:27017/"
    
    # OpenAI
    OPENAI_API_KEY: str    

    # Clickhouse
    CLICKHOUSE_HOST: str
    CLICKHOUSE_HTTP_PORT: str
    CLICKHOUSE_USER: str
    CLICKHOUSE_PASSWORD: str
    CLICKHOUSE_DATABASE: str    
    
    # APM
    APM_SERVER_URL: str
    APM_SERVICE_NAME: str
    
    # embed config
    BASE_URL_EMBED: str
    ASYNC_QWEN3_EMBED: str
    
    # Model Config
    GEMINI_REGULAR_MODEL: str = None
    GEMINI_MINI_MODEL: str = None
    GEMINI_THINKING_MODEL: str = None
    OPENAI_REGULAR_MODEL: str = None
    OPENAI_MINI_MODEL: str = None
    OPENAI_THINKING_MODEL: str = None

    # Vertex AI & Google AAPI
    BUCKET_NAME: str
    GOOGLE_PROJECT_NAME: str
    SERVICE_ACCOUNT_FILE: str
    
    # Azure API
    AZURE_API_KEY: str
    AZURE_API_KEY_002: str
    AZURE_API_KEY_DEV: str
    AZURE_API_VERSION: str
    AZURE_API_VERSION_002: str
    AZURE_API_VERSION_DEV: str
    AZURE_ENDPOINT: str
    AZURE_ENDPOINT_002: str
    AZURE_ENDPOINT_DEV: str

    # Claude Models
    CLAUDE_3_7_SONNET_MODEL: str
    CLAUDE_4_SONNET_MODEL: str

    # AWS API
    AWS_REGION: str
    AWS_ACCESS_KEY_ID: str
    AWS_SECRET_ACCESS_KEY: str
    AWS_REGION: str    
    
    # Langsmith
    langsmith_tracing: str
    langsmith_api_key: str
    langsmith_project: str
    langsmith_endpoint: str
   
    # Other
    PHOENIX_API_KEY: str = None
    PHOENIX_ENDPOINT: str = None
    BASE_URL_UPLOADER: str  
     
    model_config = SettingsConfigDict(env_file=".env")

env = Settings()

def reload():
    env.__init__()
