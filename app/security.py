from collections import defaultdict, deque
import secrets
import time
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import HTTPException, Request, Depends
from app.database import SessionLocal, User

hasher = PasswordHasher()
attempts = defaultdict(deque)
ROLES = ['Super Admin', 'Organization Admin', 'Legal Admin', 'Legal Reviewer', 'Contract Manager', 'Procurement User', 'Read-only Auditor']
REVIEWERS = {'Super Admin', 'Organization Admin', 'Legal Admin', 'Legal Reviewer'}
ADMINS = {'Super Admin', 'Organization Admin'}


def get_db():
    with SessionLocal() as db:
        yield db


def current_user(request: Request, db=Depends(get_db)):
    user = db.get(User, request.session.get('uid', ''))
    if not user or request.session.get('sv') != user.session_version:
        raise HTTPException(401, 'Please sign in to continue.')
    return user


def require_write(user):
    if user.role == 'Read-only Auditor':
        raise HTTPException(403, 'This role has read-only access.')


def require_role(user, allowed):
    if user.role not in allowed:
        raise HTTPException(403, 'Your role does not permit this action.')


def check_rate(key):
    queue = attempts[key]
    cutoff = time.monotonic() - 300
    while queue and queue[0] < cutoff:
        queue.popleft()
    if len(queue) >= 10:
        raise HTTPException(429, 'Too many attempts. Try again in five minutes.')
    queue.append(time.monotonic())


def verify_password(encoded, password):
    try:
        return hasher.verify(encoded, password)
    except (VerificationError, InvalidHashError):
        return False


def establish_session(request, user):
    request.session.clear()
    request.session.update(uid=user.id, sv=user.session_version, csrf=secrets.token_urlsafe(32))
