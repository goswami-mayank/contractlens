"""Explicit opt-in checks of the configured Supabase project; no user rows are changed."""
import os
import httpx
import pytest
from sqlalchemy import text, select
from app.config import settings
from app.cloud import load_openai_key
from app.database import Document, Base
from app.storage import check_storage, _request
from app.demo import render_sample
from app.services import process_document
from conftest import register, token
from test_processing import TEXT


@pytest.mark.skipif(os.environ.get('CL_TEST_CLOUD') != '1', reason='Requires explicit Supabase integration opt-in')
def test_real_supabase_database_storage_vault_and_api(client, workspace, monkeypatch):
    assert os.environ.get('CL_TEST_DATABASE') == 'postgres', 'Live checks require disposable PostgreSQL schemas'
    monkeypatch.setattr(settings, 'storage_backend', 'supabase')
    monkeypatch.setattr(settings, 'openai_key_source', 'vault')
    monkeypatch.setattr('app.main.submit_job', lambda *args: True)
    check_storage()
    from app.database import engine
    load_openai_key(engine)
    assert settings.openai_api_key
    with engine.connect() as connection:
        rows = connection.execute(text("SELECT tablename, rowsecurity FROM pg_tables WHERE schemaname='public'")).all()
        protection = dict(rows)
        assert all(protection.get(table.name) is True for table in Base.metadata.sorted_tables)
        assert connection.execute(text("SELECT count(*) FROM pg_trigger WHERE tgname='immutable_audit'")).scalar() >= 1
    keys = []
    try:
        register(client, 'cloud-integration@example.test')
        for filename, content, mime in [
            ('cloud-agreement.txt', TEXT.encode(), 'text/plain'),
            ('cloud-agreement.pdf', render_sample(TEXT, 'pdf'), 'application/pdf'),
        ]:
            response = client.post('/api/v1/documents/upload', headers=token(client), files={'files': (filename, content, mime)})
            assert response.status_code == 200
            item = response.json()['items'][0]
            assert 'error' not in item
            with workspace() as db:
                key = db.get(Document, item['document_id']).storage_key
                keys.append(key)
            process_document(item['document_id'])
            doc = client.get('/api/v1/documents/'+item['document_id']).json()
            assert doc['status'] in ('COMPLETED', 'NEEDS_REVIEW')
            assert client.get('/api/v1/documents/'+item['document_id']+'/download').content == content
            public = httpx.get(settings.supabase_url.rstrip('/')+'/storage/v1/object/public/'+settings.supabase_storage_bucket+'/'+key, timeout=30)
            assert not public.is_success
            if filename.endswith('.pdf'):
                preview = client.get('/api/v1/documents/'+item['document_id']+'/preview/1')
                assert preview.status_code == 200 and preview.content.startswith(b'\x89PNG')
        assert client.get('/api/v1/dashboard').status_code == 200
        assert client.get('/contracts').status_code == 200
        assert client.get('/api/v1/reports/portfolio?format=pdf').content.startswith(b'%PDF')
    finally:
        if keys:
            cleanup = _request('DELETE', 'object/'+settings.supabase_storage_bucket, json={'prefixes': keys})
            assert cleanup.is_success
