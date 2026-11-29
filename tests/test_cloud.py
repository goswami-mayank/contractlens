from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from app.cloud import load_openai_key, check_database
from app.database import database_url, make_engine
from app.config import Settings


def config(**overrides):
    return SimpleNamespace(**{
        'database_url': '', 'supabase_database_url': '', 'supabase_url': '',
        'database_user': '', 'app_env': 'development', **overrides,
    })


def test_no_implicit_local_database():
    with pytest.raises(RuntimeError, match='SUPABASE_DATABASE_URL'):
        database_url(config())


@pytest.mark.parametrize('scheme', ['postgres', 'postgresql', 'postgresql+psycopg'])
def test_supabase_uri_uses_psycopg_tls_and_takes_precedence(scheme):
    url = database_url(config(supabase_database_url=scheme+'://owner:synthetic-password@db.example.test/postgres?sslmode=disable', database_url='sqlite://'))
    assert url.drivername == 'postgresql+psycopg'
    assert url.query['sslmode'] == 'require'
    engine = make_engine(url)
    assert engine.hide_parameters is True
    engine.dispose()


def test_sqlite_only_for_explicit_tests():
    with pytest.raises(RuntimeError, match='SQLite'):
        database_url(config(database_url='sqlite://'))
    assert database_url(config(database_url='sqlite://', app_env='test')).drivername == 'sqlite'


def test_invalid_uri_error_does_not_include_input():
    with pytest.raises(RuntimeError) as error:
        database_url(config(supabase_database_url='synthetic-secret-invalid-uri'))
    assert 'synthetic-secret' not in str(error.value)


def test_settings_repr_hides_secrets():
    value = Settings(_env_file=None, app_secret_key='session-secret-test', database_password='db-secret-test',
                     openai_api_key='openai-secret-test', SUPABASE_SECRET_KEY='supabase-secret-test')
    for secret in ('session-secret-test', 'db-secret-test', 'openai-secret-test', 'supabase-secret-test'):
        assert secret not in repr(value)


def test_vault_key_loaded_into_memory_over_env():
    engine = MagicMock()
    engine.dialect.name = 'postgresql'
    connection = engine.connect.return_value.__enter__.return_value
    connection.execute.return_value.scalar_one_or_none.return_value = 'vault-synthetic-test-key'
    settings = SimpleNamespace(openai_key_source='vault', openai_vault_secret_name='OPENAI_API_KEY', openai_api_key='env-synthetic-test-key')
    load_openai_key(engine, settings)
    assert settings.openai_api_key == 'vault-synthetic-test-key'
    statement, parameters = connection.execute.call_args.args
    assert parameters == {'name': 'OPENAI_API_KEY'}
    assert 'vault.decrypted_secrets' in str(statement)


def test_vault_errors_are_sanitized_and_do_not_fall_back():
    engine = MagicMock()
    engine.dialect.name = 'postgresql'
    engine.connect.side_effect = OperationalError('synthetic-sensitive-dsn', {}, Exception('synthetic-sensitive-password'))
    settings = SimpleNamespace(openai_key_source='vault', openai_vault_secret_name='OPENAI_API_KEY', openai_api_key='env-synthetic-test-key')
    with pytest.raises(RuntimeError) as error:
        load_openai_key(engine, settings)
    assert 'synthetic-sensitive' not in str(error.value)
    assert error.value.__suppress_context__


def test_missing_vault_secret_blocks_startup():
    engine = MagicMock()
    engine.dialect.name = 'postgresql'
    engine.connect.return_value.__enter__.return_value.execute.return_value.scalar_one_or_none.return_value = None
    with pytest.raises(RuntimeError, match='missing or empty'):
        load_openai_key(engine, SimpleNamespace(openai_key_source='vault', openai_vault_secret_name='OPENAI_API_KEY'))


def test_database_readiness_requires_migrations():
    engine = create_engine('sqlite://')
    with pytest.raises(RuntimeError, match='not initialized'):
        check_database(engine)
    engine.dispose()


def test_model_name_is_preferred_and_ocr_inherits_it(monkeypatch):
    monkeypatch.setenv('OPENAI_MODEL_NAME', 'shared-model-test')
    monkeypatch.setenv('OPENAI_MODEL', 'legacy-model-test')
    monkeypatch.setenv('OCR_MODEL', '')
    config = Settings(_env_file=None)
    assert config.openai_model == 'shared-model-test'
    assert config.resolved_ocr_model == 'shared-model-test'
    config.ocr_model = 'explicit-vision-model-test'
    assert config.resolved_ocr_model == 'explicit-vision-model-test'


def test_ocr_request_uses_the_shared_model(monkeypatch):
    from app import ocr
    from app.config import settings
    monkeypatch.setattr(settings, 'openai_api_key', 'synthetic-test-key')
    monkeypatch.setattr(settings, 'openai_model', 'shared-model-test')
    monkeypatch.setattr(settings, 'ocr_model', '')
    client = MagicMock()
    client.responses.create.return_value = SimpleNamespace(status='completed', output_text='Synthetic transcription')
    monkeypatch.setattr(ocr, 'OpenAI', lambda **kwargs: client)
    assert ocr.transcribe_page(b'synthetic-image') == 'Synthetic transcription'
    assert client.responses.create.call_args.kwargs['model'] == 'shared-model-test'
