"""Private Supabase objects, always accessed through authorized application routes."""
from pathlib import Path
import re
import httpx
from app.config import ROOT, settings


class StorageError(RuntimeError):
    pass


def validate_key(key):
    if not re.fullmatch(r'[a-f0-9-]+\.(pdf|docx|txt|xlsx)', key):
        raise ValueError('Invalid storage reference')
    return key


def storage_dir():
    path = Path(settings.upload_dir)
    if not path.is_absolute():
        path = ROOT / path
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


def stored_path(key):
    return storage_dir() / validate_key(key)


def _request(method, path, **kwargs):
    if not settings.supabase_url or not settings.supabase_secret_key:
        raise StorageError('Configure SUPABASE_URL and SUPABASE_SECRET_KEY for private document storage.')
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,62}', settings.supabase_storage_bucket):
        raise StorageError('Invalid SUPABASE_STORAGE_BUCKET name.')
    if not settings.supabase_url.startswith('https://'):
        raise StorageError('SUPABASE_URL must use HTTPS.')
    headers = {'apikey': settings.supabase_secret_key}
    # Legacy service-role keys are JWTs; new sb_secret keys belong only in apikey.
    if not settings.supabase_secret_key.startswith('sb_secret_'):
        headers['Authorization'] = 'Bearer ' + settings.supabase_secret_key
    headers.update(kwargs.pop('headers', {}))
    try:
        response = httpx.request(method, settings.supabase_url.rstrip('/') + '/storage/v1/' + path,
                                 headers=headers, timeout=60, **kwargs)
    except httpx.HTTPError:
        raise StorageError('Private document storage is temporarily unavailable.') from None
    return response


def check_storage(create=False):
    if settings.storage_backend == 'local' and settings.app_env == 'test':
        return
    if settings.storage_backend != 'supabase':
        raise StorageError('STORAGE_BACKEND must be supabase (local is reserved for tests).')
    bucket = settings.supabase_storage_bucket
    response = _request('GET', 'bucket/' + bucket)
    if response.status_code in (400, 404) and create:
        created = _request('POST', 'bucket', json={
            'id': bucket, 'name': bucket, 'public': False,
            'file_size_limit': settings.max_upload_size_mb * 1024 * 1024,
            'allowed_mime_types': ['application/pdf', 'text/plain',
                                   'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                                   'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'],
        })
        if not created.is_success:
            raise StorageError('Could not create the private Supabase storage bucket.')
        response = _request('GET', 'bucket/' + bucket)
    if not response.is_success:
        raise StorageError('Cannot access the storage bucket. Run python -m scripts.setup_supabase and check the server secret key.')
    if response.json().get('public') is not False:
        raise StorageError('The document bucket must be private. Disable public access in Supabase Storage.')


def save_document(key, content, mime):
    validate_key(key)
    if settings.storage_backend == 'local' and settings.app_env == 'test':
        stored_path(key).write_bytes(content)
        return
    if settings.storage_backend != 'supabase':
        raise StorageError('Invalid storage backend.')
    response = _request('POST', 'object/' + settings.supabase_storage_bucket + '/' + key,
                        content=content, headers={'Content-Type': mime, 'x-upsert': 'false'})
    if not response.is_success:
        raise StorageError('Could not save the document to private storage. Please retry.')


def read_document(key):
    validate_key(key)
    if settings.storage_backend == 'local' and settings.app_env == 'test':
        return stored_path(key).read_bytes()
    if settings.storage_backend != 'supabase':
        raise StorageError('Invalid storage backend.')
    response = _request('GET', 'object/' + settings.supabase_storage_bucket + '/' + key)
    if not response.is_success:
        raise StorageError('The original document is unavailable in private storage.')
    return response.content
