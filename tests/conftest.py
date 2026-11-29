import pytest
import os
from uuid import uuid4

# Tests never select the live database or Vault implicitly.
os.environ['APP_ENV'] = 'test'
if os.environ.get('CL_TEST_DATABASE') != 'postgres':
    os.environ['DATABASE_URL'] = 'sqlite:///:memory:'
    os.environ['SUPABASE_DATABASE_URL'] = ''
    os.environ['SUPABASE_DB_URL'] = ''
os.environ['STORAGE_BACKEND'] = 'local'
os.environ['OPENAI_KEY_SOURCE'] = 'env'

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from app.database import Base, make_engine
from app.main import app
from app.security import get_db, attempts
import app.services as services
from app.config import settings


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    schema=None
    if os.environ.get('CL_TEST_DATABASE')=='postgres':
        from app.database import engine as application_engine
        from sqlalchemy.schema import CreateSchema
        schema='test_contractlens_'+uuid4().hex
        engine=make_engine(application_engine.url)
        with engine.begin() as connection:
            connection.execute(CreateSchema(schema))
        engine=engine.execution_options(schema_translate_map={None:schema})
    else:
        engine = make_engine('sqlite:///' + (tmp_path / 'test.db').as_posix())
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(services, 'SessionLocal', factory)
    monkeypatch.setattr(settings, 'upload_dir', str(tmp_path / 'uploads'))
    monkeypatch.setattr(settings, 'semantic_metadata_enabled', False)
    attempts.clear()
    def db_override():
        with factory() as db:
            yield db
    app.dependency_overrides[get_db] = db_override
    # Lifespan is deliberately not run: tests use an isolated schema, never the user's database.
    yield factory
    app.dependency_overrides.clear()
    if schema:
        from sqlalchemy.schema import DropSchema
        with engine.begin() as connection:
            connection.execute(DropSchema(schema,cascade=True))
    engine.dispose()


@pytest.fixture
def client(workspace):
    return TestClient(app)


def token(client):
    return {'X-CSRF-Token': client.get('/api/v1/auth/csrf').json()['csrf']}


def register(client, email='reviewer@example.test'):
    response = client.post('/api/v1/auth/register', headers=token(client), json={'email': email, 'password': 'Test-only-password-2026!', 'name': 'Test Reviewer', 'organization': 'Test Organization'})
    assert response.status_code == 200, response.text
    return token(client)
