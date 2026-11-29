import hashlib
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import Base, make_engine, Organization, User, Contract, Document
from app.config import settings
from app.security import hasher, verify_password
from scripts.migrate_local_data import copy_data


def test_migration_preserves_login_records_ids_and_originals(tmp_path, monkeypatch):
    source = make_engine('sqlite:///'+(tmp_path/'source.db').as_posix())
    target = make_engine('sqlite:///'+(tmp_path/'target.db').as_posix())
    Base.metadata.create_all(source)
    Base.metadata.create_all(target)
    originals = tmp_path/'originals'
    originals.mkdir()
    content = b'Migration test agreement'
    key = 'abc-123.txt'
    (originals/key).write_bytes(content)
    monkeypatch.setattr(settings, 'upload_dir', str(tmp_path/'target-uploads'))
    with Session(source) as db:
        org = Organization(name='Migration Organization')
        db.add(org); db.flush()
        user = User(org_id=org.id, name='Migrated User', email='migration@example.test', password_hash=hasher.hash('Migration-password-2026!'))
        contract = Contract(org_id=org.id, title='Preserved agreement')
        db.add_all([user, contract]); db.flush()
        document = Document(contract_id=contract.id, filename='original.txt', mime='text/plain', size=len(content), checksum=hashlib.sha256(content).hexdigest(), storage_key=key, uploaded_by=user.id)
        db.add(document); db.commit()
        user_id, document_id = user.id, document.id
    assert copy_data(source, target, originals)['users'] == 1
    with Session(target) as db:
        assert db.scalar(select(User)) is None
    copy_data(source, target, originals, apply=True)
    with Session(target) as db:
        user = db.get(User, user_id)
        assert verify_password(user.password_hash, 'Migration-password-2026!')
        assert db.get(Document, document_id).storage_key == key
    assert (tmp_path/'target-uploads'/key).read_bytes() == content
    assert not any(copy_data(source, target, originals, apply=True).values())
    assert (originals/key).read_bytes() == content
    (originals/key).write_bytes(b'Changed source file')
    with pytest.raises(RuntimeError, match='checksum'):
        copy_data(source, target, originals, apply=True)
    source.dispose(); target.dispose()
