"""Create a private workspace and administrator through a non-echoing console prompt."""
from getpass import getpass
from sqlalchemy import select
from app.database import SessionLocal,Organization,User
from app.security import hasher

def main():
    name=input('Administrator name: ').strip()
    email=input('Email: ').strip().lower()
    organization=input('Organization: ').strip()
    password=getpass('Password (12+ characters): ')
    if not name or not organization or '@' not in email or len(password)<12:
        raise SystemExit('Supply a name, organization, valid email and a password of at least 12 characters.')
    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.email==email)):
            raise SystemExit('That email already exists.')
        org=Organization(name=organization);db.add(org);db.flush()
        db.add(User(org_id=org.id,name=name,email=email,role='Organization Admin',password_hash=hasher.hash(password)))
        db.commit()
    print('Private workspace administrator created.')

if __name__=='__main__':
    main()
