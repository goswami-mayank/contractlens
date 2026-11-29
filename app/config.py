from pathlib import Path
import secrets
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import AliasChoices, Field

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / '.env', extra='ignore', hide_input_in_errors=True)
    app_name: str = 'ContractLens AI'
    app_env: str = 'development'
    app_secret_key: str = Field('', repr=False)
    session_expire_minutes: int = 60
    database_url: str = Field('', repr=False)
    supabase_database_url: str = Field('', repr=False, validation_alias=AliasChoices('SUPABASE_DATABASE_URL', 'SUPABASE_DB_URL'))
    supabase_url: str = ''
    supabase_secret_key: str = Field('', repr=False, validation_alias=AliasChoices('SUPABASE_SECRET_KEY', 'SUPABASE_SERVICE_ROLE_KEY'))
    supabase_storage_bucket: str = 'contractlens-documents'
    storage_backend: str = 'supabase'
    openai_key_source: str = 'vault'
    openai_vault_secret_name: str = 'OPENAI_API_KEY'
    database_host: str = 'localhost'
    database_port: int = 5432
    database_name: str = 'contractlens_db'
    database_user: str = ''
    database_password: str = Field('', repr=False)
    database_sslmode: str = 'prefer'
    openai_api_key: str = Field('', repr=False)
    openai_model: str = Field('', validation_alias=AliasChoices('OPENAI_MODEL_NAME','OPENAI_MODEL','OPENAI_CHAT_MODEL','MODEL_NAME','LLM_MODEL','GPT_MODEL','MODEL'))
    openai_embedding_model: str = ''
    ai_enabled: bool = False
    upload_dir: str = 'data/uploads'
    max_upload_size_mb: int = 30
    max_document_pages: int = 500
    ocr_enabled: bool = True
    ocr_language: str = 'eng'
    ocr_model: str = ''
    semantic_metadata_enabled: bool = True
    semantic_metadata_max_chars: int = Field(12000, ge=2000, le=30000)
    seed_demo: bool = False
    vector_search_enabled: bool = False

    @property
    def resolved_ocr_model(self):
        return self.ocr_model or self.openai_model

    def secret(self):
        if self.app_secret_key:
            return self.app_secret_key
        if self.app_env == 'production':
            raise RuntimeError('APP_SECRET_KEY is required in production')
        target = ROOT / 'data' / '.session-key'
        target.parent.mkdir(exist_ok=True)
        if not target.exists():
            target.write_text(secrets.token_urlsafe(48))
        return target.read_text().strip()


settings = Settings()
