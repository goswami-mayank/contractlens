"""Server-only Vault access; secret values must never be returned or logged."""
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app.config import settings
from app.database import engine


def load_openai_key(db_engine=engine, config=settings):
    if config.openai_key_source == 'env':
        return
    if config.openai_key_source != 'vault':
        raise RuntimeError('OPENAI_KEY_SOURCE must be vault or env.')
    if db_engine.dialect.name != 'postgresql':
        raise RuntimeError('Supabase Vault requires PostgreSQL.')
    try:
        with db_engine.connect() as connection:
            key = connection.execute(text(
                'SELECT decrypted_secret FROM vault.decrypted_secrets WHERE name = :name'
            ), {'name': config.openai_vault_secret_name}).scalar_one_or_none()
    except SQLAlchemyError:
        raise RuntimeError('Cannot read the OpenAI secret from Supabase Vault. Apply migrations and check the database role permissions.') from None
    if not key or not key.strip():
        raise RuntimeError('The configured OpenAI secret is missing or empty in Supabase Vault.')
    # Existing AI integrations consume this in process memory. Never write it to .env.
    config.openai_api_key = key.strip()


def check_database(db_engine=engine):
    try:
        with db_engine.connect() as connection:
            revision = connection.execute(text('SELECT version_num FROM alembic_version')).scalar_one()
    except SQLAlchemyError:
        raise RuntimeError('Database unavailable or not initialized. Run python -m scripts.setup_supabase first.') from None
    if revision != '0002':
        raise RuntimeError('Database migrations are pending. Run python -m scripts.setup_supabase.')
