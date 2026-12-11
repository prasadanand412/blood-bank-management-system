import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "Blood Bank Management System"
    API_V1_STR: str = "/api/v1"
    
    # Database
    POSTGRES_SERVER: str = os.getenv("POSTGRES_SERVER", "localhost")
    POSTGRES_USER: str = os.getenv("POSTGRES_USER", "postgres")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "postgres")
    POSTGRES_DB: str = os.getenv("POSTGRES_DB", "bloodbank")
    POSTGRES_PORT: str = os.getenv("POSTGRES_PORT", "5432")
    
    # Full connection string override (e.g. Supabase pooler URL in production)
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")
    POSTGRES_SSLMODE: str = os.getenv("POSTGRES_SSLMODE", "")

    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:
        if self.DATABASE_URL:
            # Pin the psycopg2 driver: newer SQLAlchemy defaults bare
            # postgresql:// URLs to the psycopg (v3) dialect.
            url = self.DATABASE_URL
            if url.startswith("postgresql://"):
                url = "postgresql+psycopg2://" + url[len("postgresql://"):]
            elif url.startswith("postgres://"):
                url = "postgresql+psycopg2://" + url[len("postgres://"):]
            return url
        import urllib.parse
        encoded_pwd = urllib.parse.quote_plus(self.POSTGRES_PASSWORD)
        uri = f"postgresql+psycopg2://{self.POSTGRES_USER}:{encoded_pwd}@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        if self.POSTGRES_SSLMODE:
            uri += f"?sslmode={self.POSTGRES_SSLMODE}"
        return uri
    
    # Security
    SECRET_KEY: str = os.getenv("SECRET_KEY", "your-super-secret-key-change-in-production")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7 # 7 days
    
    class Config:
        case_sensitive = True
        env_file = ".env"

settings = Settings()
