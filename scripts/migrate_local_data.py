"""Copy existing records and originals to Supabase, preserving IDs and password hashes.

The default is a read-only check. --apply copies data; it never deletes source rows.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.engine import URL
from app.config import ROOT, settings
from app.database import Base, Document, engine, make_engine
from app.storage import validate_key, save_document, read_document, check_storage, StorageError


def copy_data(source_engine, target_engine, upload_root, apply=False):
    if source_engine.url == target_engine.url:
        raise RuntimeError('Source and target must be different databases.')
    records = {}
    with source_engine.connect() as source:
        if source_engine.dialect.name == 'postgresql':
            source.exec_driver_sql('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        for table in Base.metadata.sorted_tables:
            records[table.name] = [dict(row) for row in source.execute(select(table)).mappings()]
    root = Path(upload_root).resolve()
    originals = []
    for doc in records[Document.__tablename__]:
        path = root / validate_key(doc['storage_key'])
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != doc['checksum']:
            raise RuntimeError('An original file is missing or has an unexpected checksum. Source data was not modified.')
        originals.append((doc['storage_key'], path, doc['mime']))
    # Validate every collision before uploading or inserting anything.
    pending = {}
    with target_engine.connect() as target:
        for table in Base.metadata.sorted_tables:
            existing = {row['id']: dict(row) for row in target.execute(select(table)).mappings()}
            pending[table.name] = []
            for row in records[table.name]:
                if row['id'] in existing:
                    if row != existing[row['id']]:
                        raise RuntimeError('A source identifier conflicts with different target data. No records were replaced.')
                else:
                    pending[table.name].append(row)
    counts = {name: len(rows) for name, rows in pending.items()}
    if not apply:
        return counts
    def transfer(item):
        key, path, mime = item
        content = path.read_bytes()
        try:
            save_document(key, content, mime)
        except StorageError:
            # Retry safely if a previous attempt uploaded the same immutable object.
            if read_document(key) != content:
                raise RuntimeError('An existing storage object has different contents.') from None
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(transfer, originals))
    # All relational rows commit together; retries never overwrite existing data.
    with target_engine.begin() as target:
        for table in Base.metadata.sorted_tables:
            rows = pending[table.name]
            for offset in range(0, len(rows), 500):
                target.execute(table.insert(), rows[offset:offset+500])
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', choices=['project-postgres', 'sqlite'], default='project-postgres')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    try:
        if args.source == 'project-postgres':
            from scripts.setup_postgres import start_local
            start_local()
            local = json.loads((ROOT/'data'/'.postgres.json').read_text())
            url = URL.create('postgresql+psycopg', username='contractlens', password=local['password'], host='127.0.0.1', port=local['port'], database='contractlens_db')
        else:
            path = ROOT/'data'/'contractlens.db'
            if not path.is_file():
                raise RuntimeError('Source SQLite file does not exist.')
            url = 'sqlite:///'+path.as_posix()
        source = make_engine(url)
        try:
            upload_root = Path(settings.upload_dir)
            if not upload_root.is_absolute():
                upload_root = ROOT/upload_root
            if args.apply:
                check_storage()
            counts = copy_data(source, engine, upload_root, apply=args.apply)
        finally:
            source.dispose()
    except Exception as exc:
        print('Migration failed ('+type(exc).__name__+'). Check source files, target conflicts, and connectivity. No credentials were displayed; source data was not changed.')
        return 1
    print(('Copied' if args.apply else 'Ready to copy')+' '+str(sum(counts.values()))+' records across '+str(len(counts))+' tables. Source data preserved.')
    print('Organizations: '+str(counts['organizations'])+'; users: '+str(counts['users'])+'; contracts: '+str(counts['contracts'])+'; originals: '+str(counts['contract_documents']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
