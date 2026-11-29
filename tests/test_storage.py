import httpx
import pytest
from app import storage
from app.config import settings


@pytest.fixture
def cloud_storage(monkeypatch):
    monkeypatch.setattr(settings, 'storage_backend', 'supabase')
    monkeypatch.setattr(settings, 'supabase_url', 'https://example.supabase.co')
    monkeypatch.setattr(settings, 'supabase_secret_key', 'sb_secret_synthetic-test-key')
    monkeypatch.setattr(settings, 'supabase_storage_bucket', 'contractlens-documents')


def test_private_object_roundtrip_uses_server_key(cloud_storage, monkeypatch, tmp_path):
    calls = []
    content = b'Confidential synthetic agreement'
    def request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return httpx.Response(200, content=content)
    monkeypatch.setattr(storage.httpx, 'request', request)
    monkeypatch.setattr(settings, 'upload_dir', str(tmp_path/'unused'))
    key = 'abc-123.txt'
    storage.save_document(key, content, 'text/plain')
    assert storage.read_document(key) == content
    assert not (tmp_path/'unused').exists()
    for method, url, kwargs in calls:
        assert url.endswith('/object/contractlens-documents/'+key)
        assert kwargs['headers']['apikey'] == 'sb_secret_synthetic-test-key'
        assert 'Authorization' not in kwargs['headers']
    assert calls[0][2]['headers']['x-upsert'] == 'false'


def test_public_bucket_refused(cloud_storage, monkeypatch):
    monkeypatch.setattr(storage.httpx, 'request', lambda *a, **k: httpx.Response(200, json={'public': True}))
    with pytest.raises(storage.StorageError, match='must be private'):
        storage.check_storage()


@pytest.mark.parametrize('key', ['../escape.txt', 'a/secret.txt', 'a\\secret.txt', 'abc.exe', '%2e%2e.txt'])
def test_invalid_key_never_contacts_storage(cloud_storage, monkeypatch, key):
    def unexpected(*a, **k):
        pytest.fail('Invalid keys must be rejected before HTTP access')
    monkeypatch.setattr(storage.httpx, 'request', unexpected)
    with pytest.raises(ValueError):
        storage.read_document(key)


def test_storage_failure_does_not_expose_response_body(cloud_storage, monkeypatch):
    monkeypatch.setattr(storage.httpx, 'request', lambda *a, **k: httpx.Response(403, text='synthetic-sensitive-response'))
    with pytest.raises(storage.StorageError) as error:
        storage.read_document('abc.txt')
    assert 'synthetic-sensitive' not in str(error.value)


def test_storage_error_response_is_safe(client, monkeypatch):
    from conftest import register, token
    from test_processing import TEXT
    register(client)
    def unavailable(*a, **k):
        raise storage.StorageError('Could not save the document to private storage. Please retry.')
    monkeypatch.setattr('app.services.save_document', unavailable)
    result = client.post('/api/v1/documents/upload', headers=token(client), files={'files': ('agreement.txt', TEXT.encode(), 'text/plain')})
    assert result.status_code == 503
    assert result.json()['detail'].startswith('Could not save')
    assert client.get('/api/v1/contracts').json()['total'] == 0
