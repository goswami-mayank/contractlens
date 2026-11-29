from contextlib import asynccontextmanager
from datetime import date, timedelta
from typing import Literal
from pathlib import Path
import secrets
import re
from fastapi import FastAPI, Request, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from starlette.concurrency import run_in_threadpool
from sqlalchemy import select, func, or_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from pydantic import BaseModel, Field, ConfigDict
from app.config import settings, ROOT
from app.database import engine, SessionLocal, Organization, User, Contract, Document, Page, Clause, Finding, Obligation, ReviewDecision, AnalysisRun, Comparison, Audit, Policy, ChatSession, ChatMessage
from app.security import get_db, current_user, require_write, require_role, hasher, verify_password, establish_session, check_rate, REVIEWERS, ADMINS, ROLES
from app.services import audit, upload, latest_document, latest_ids, submit_job, compare_documents, retrieve
from app.processing import DocumentError, TAXONOMY
from app.demo import seed_portfolio, SCENARIOS, contract_text, render_sample
from app.reports import export_rows
from app.cloud import check_database, load_openai_key
from app.storage import check_storage, read_document, StorageError


@asynccontextmanager
async def lifespan(app):
    check_database()
    check_storage()
    load_openai_key()
    if settings.seed_demo and settings.app_env != 'production':
        seed_portfolio()
    with SessionLocal() as db:
        interrupted = list(db.scalars(select(Document).where(Document.status.in_(['QUEUED', 'PROCESSING', 'EXTRACTED', 'ANALYZING']))))
        for doc in interrupted:
            submit_job(doc.id)
    yield


app = FastAPI(title='ContractLens AI', version='1.0.0', lifespan=lifespan)
templates = Jinja2Templates(directory=str(ROOT / 'app' / 'templates'))
app.mount('/static', StaticFiles(directory=str(ROOT / 'app' / 'static')), name='static')


@app.exception_handler(StorageError)
async def storage_error(request, exc):
    return JSONResponse({'detail': str(exc)}, status_code=503)


@app.exception_handler(SQLAlchemyError)
async def database_error(request, exc):
    return JSONResponse({'detail': 'Database operation failed. Please try again later.'}, status_code=503)


@app.middleware('http')
async def csrf_and_headers(request: Request, call_next):
    # Asset requests must not mint session cookies: parallel asset responses can
    # otherwise overwrite a freshly rotated login/logout session in the browser.
    session_route = not request.url.path.startswith('/static/') and request.url.path != '/health'
    if session_route and 'csrf' not in request.session:
        request.session['csrf'] = secrets.token_urlsafe(32)
    if session_route and request.method not in ('GET', 'HEAD', 'OPTIONS'):
        provided = request.headers.get('x-csrf-token', '')
        if not secrets.compare_digest(provided, request.session['csrf']):
            return JSONResponse({'detail': 'Invalid CSRF token. Refresh the page and try again.'}, 403)
        if request.headers.get('sec-fetch-site') == 'cross-site':
            return JSONResponse({'detail': 'Cross-site requests are not permitted.'}, 403)
    response = await call_next(request)
    response.headers.update({'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY', 'Referrer-Policy': 'same-origin', 'Cache-Control': 'no-store', 'Content-Security-Policy': "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-src 'self' blob:; object-src 'none'; base-uri 'self'; form-action 'self'"})
    return response


# Session middleware must wrap CSRF middleware so request.session is populated first.
app.add_middleware(SessionMiddleware, secret_key=settings.secret(), session_cookie='contractlens_session', max_age=settings.session_expire_minutes * 60, same_site='strict', https_only=settings.app_env == 'production')


def get_contract(db, user, contract_id):
    contract = db.scalar(select(Contract).where(Contract.id == contract_id, Contract.org_id == user.org_id, Contract.archived == False))
    if not contract:
        raise HTTPException(404, 'Contract not found.')
    return contract


def get_document(db, user, document_id):
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(404, 'Document not found.')
    get_contract(db, user, doc.contract_id)
    return doc


def serialize(obj, excluded=()):
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns if c.name not in excluded}


class LoginInput(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=200)


class RegisterInput(LoginInput):
    name: str = Field(min_length=2, max_length=120)
    organization: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=12, max_length=200)


@app.get('/health')
def health():
    try:
        with SessionLocal() as db:
            db.execute(select(1))
    except SQLAlchemyError:
        return JSONResponse({'status': 'unavailable', 'database': engine.dialect.name}, status_code=503)
    return {'status': 'ok', 'database': engine.dialect.name}


@app.get('/api/v1/auth/csrf')
def csrf(request: Request):
    return {'csrf': request.session['csrf']}


@app.post('/api/v1/auth/register')
def register(data: RegisterInput, request: Request, db=Depends(get_db)):
    check_rate(request.client.host)
    email = data.email.strip().lower()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        raise HTTPException(422, 'Enter a valid email address.')
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, 'An account with that email already exists.')
    org = Organization(name=data.organization)
    try:
        db.add(org)
        db.flush()
        user = User(org_id=org.id, name=data.name, email=email, password_hash=hasher.hash(data.password), role='Organization Admin')
        db.add(user)
        db.flush()
        audit(db, org.id, user.id, 'User registered', user.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'An account with that email already exists.') from None
    establish_session(request, user)
    return {'ok': True}


@app.post('/api/v1/auth/login')
def login(data: LoginInput, request: Request, db=Depends(get_db)):
    check_rate(request.client.host)
    user = db.scalar(select(User).where(User.email == data.email.strip().lower()))
    # Dummy Argon2 check also covers unknown accounts.
    encoded = user.password_hash if user else hasher.hash('unused-account-password')
    if not verify_password(encoded, data.password) or not user:
        raise HTTPException(401, 'Email or password is incorrect.')
    establish_session(request, user)
    audit(db, user.org_id, user.id, 'User logged in', user.id)
    db.commit()
    return {'ok': True}


@app.post('/api/v1/auth/demo')
def demo_login(request: Request, db=Depends(get_db)):
    if settings.app_env == 'production' or not settings.seed_demo:
        raise HTTPException(404)
    user = db.scalar(select(User).where(User.email == 'demo@contractlens.local'))
    if not user:
        raise HTTPException(503, 'Demo portfolio is not ready yet.')
    establish_session(request, user)
    audit(db, user.org_id, user.id, 'Demo session started', user.id)
    db.commit()
    return {'ok': True}


@app.post('/api/v1/auth/logout')
def logout(request: Request, user=Depends(current_user), db=Depends(get_db)):
    user.session_version += 1
    audit(db, user.org_id, user.id, 'User logged out', user.id)
    db.commit()
    request.session.clear()
    return {'ok': True}


@app.get('/api/v1/auth/me')
def me(user=Depends(current_user)):
    return serialize(user, ('password_hash', 'session_version'))


def filtered_contracts(user, q='', department='', status='', kind='', since=''):
    stmt = select(Contract).where(Contract.org_id == user.org_id, Contract.archived == False)
    if q:
        stmt = stmt.where(or_(Contract.title.ilike('%'+q+'%'), Contract.counterparty.ilike('%'+q+'%')))
    if department:
        stmt = stmt.where(Contract.department == department)
    if status:
        stmt = stmt.where(Contract.status == status)
    if kind:
        stmt = stmt.where(Contract.kind == kind)
    if since:
        try:
            since_date=date.fromisoformat(since)
        except ValueError:
            raise HTTPException(422,'Use a valid ISO date for the upload filter.')
        stmt = stmt.where(Contract.created_at >= since_date)
    return stmt


def dashboard(db, user, department='', since=''):
    stmt = filtered_contracts(user, department=department, since=since)
    sub = stmt.subquery()
    count = db.scalar(select(func.count()).select_from(sub)) or 0
    contract_ids = select(sub.c.id)
    risks = select(Finding).where(Finding.contract_id.in_(contract_ids), Finding.document_id.in_(latest_ids(db, user.org_id)))
    risk_sub = risks.subquery()
    severity = dict(db.execute(select(risk_sub.c.severity, func.count()).group_by(risk_sub.c.severity)).all())
    currencies = dict(db.execute(select(sub.c.currency, func.sum(sub.c.value)).where(sub.c.value.is_not(None)).group_by(sub.c.currency)).all())
    today = date.today()
    expiring = list(db.scalars(stmt.where(Contract.expiry_date >= today.isoformat(), Contract.expiry_date <= (today+timedelta(days=90)).isoformat()).order_by(Contract.expiry_date).limit(6)))
    recent = list(db.scalars(stmt.order_by(Contract.created_at.desc()).limit(6)))
    feed = list(db.execute(risks.join(Contract).add_columns(Contract.title).where(Finding.kind != 'missing').order_by(Finding.created_at.desc()).limit(5)))
    active = db.scalar(select(func.count()).select_from(sub).where(sub.c.status == 'Active')) or 0
    pending = db.scalar(select(func.count()).select_from(sub).where(sub.c.status == 'Pending review')) or 0
    outstanding = db.scalar(select(func.count()).select_from(Obligation).join(Clause).where(Obligation.contract_id.in_(contract_ids), Clause.document_id.in_(latest_ids(db, user.org_id)), Obligation.status.notin_(['Completed', 'Waived']))) or 0
    month_expr = func.substr(func.cast(sub.c.created_at, __import__('sqlalchemy').String), 1, 7)
    volume = dict(db.execute(select(month_expr, func.count()).group_by(month_expr).order_by(month_expr)).all())
    dept = dict(db.execute(select(sub.c.department, func.count()).group_by(sub.c.department)).all())
    kinds = dict(db.execute(select(sub.c.kind, func.count()).group_by(sub.c.kind)).all())
    workload=dict(db.execute(select(sub.c.status,func.count()).group_by(sub.c.status)).all())
    obligation_status=dict(db.execute(select(Obligation.status,func.count()).join(Clause).where(Obligation.contract_id.in_(contract_ids),Clause.document_id.in_(latest_ids(db,user.org_id))).group_by(Obligation.status)).all())
    expiry_buckets={}
    for label,low,high in [('Expired',None,-1),('Next 30 days',0,30),('31–60 days',31,60),('61–90 days',61,90)]:
        conditions=[sub.c.expiry_date.is_not(None)]
        if low is not None:
            conditions.append(sub.c.expiry_date>=(today+timedelta(days=low)).isoformat())
        conditions.append(sub.c.expiry_date<=(today+timedelta(days=high)).isoformat())
        expiry_buckets[label]=db.scalar(select(func.count()).select_from(sub).where(*conditions)) or 0
    risk_contracts = db.scalar(select(func.count(func.distinct(risk_sub.c.contract_id))).where(risk_sub.c.severity.in_(['CRITICAL','HIGH']))) or 0
    return dict(total=count, active=active, pending=pending, currencies=currencies, severity=severity, expiring=expiring, recent=recent, feed=feed, outstanding=outstanding, volume=volume, departments=dept, kinds=kinds, risk_contracts=risk_contracts,workload=workload,obligation_status=obligation_status,expiry_buckets=expiry_buckets)


@app.get('/api/v1/dashboard')
def dashboard_api(department: str = '', since: str = '', user=Depends(current_user), db=Depends(get_db)):
    d = dashboard(db, user, department, since)
    return {k: v for k, v in d.items() if k not in ('expiring', 'recent', 'feed')}


@app.get('/api/v1/contracts')
def contracts_api(q: str = '', department: str = '', status: str = '', kind: str = '', page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), user=Depends(current_user), db=Depends(get_db)):
    stmt = filtered_contracts(user, q, department, status, kind)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    return {'total': total, 'page': page, 'items': [serialize(c) for c in db.scalars(stmt.order_by(Contract.created_at.desc()).offset((page-1)*page_size).limit(page_size))]}


@app.get('/api/v1/contracts/{contract_id}')
def contract_api(contract_id: str, user=Depends(current_user), db=Depends(get_db)):
    return serialize(get_contract(db, user, contract_id))


class ContractPatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=300)
    kind: str | None = Field(None, max_length=100)
    department: str | None = Field(None, max_length=60)
    status: Literal['Active', 'Pending review', 'Negotiation', 'Expired', 'Approved'] | None = None


class ContractCreate(BaseModel):
    title: str = Field(min_length=1,max_length=300)
    kind: str = Field('Unclassified',max_length=100)
    department: str = Field('Legal',max_length=60)


@app.post('/api/v1/contracts')
def create_contract(data:ContractCreate,user=Depends(current_user),db=Depends(get_db)):
    require_write(user)
    contract=Contract(org_id=user.org_id,**data.model_dump())
    db.add(contract);db.flush()
    audit(db,user.org_id,user.id,'Contract created',contract.id)
    db.commit()
    return serialize(contract)


@app.patch('/api/v1/contracts/{contract_id}')
def patch_contract(contract_id: str, data: ContractPatch, user=Depends(current_user), db=Depends(get_db)):
    require_write(user)
    contract = get_contract(db, user, contract_id)
    if data.status == 'Approved':
        require_role(user, REVIEWERS)
        doc = latest_document(db, contract_id)
        pending = db.scalar(select(func.count()).select_from(Finding).where(Finding.document_id == doc.id, Finding.status.in_(['Pending review', 'Escalated']))) if doc else 0
        if pending:
            raise HTTPException(409, 'Resolve pending and escalated findings before approving the contract.')
    changes = data.model_dump(exclude_none=True)
    for key, value in changes.items():
        setattr(contract, key, value)
    if data.kind:
        contract.metadata_fields={**contract.metadata_fields,'classification_override':data.kind}
    audit(db, user.org_id, user.id, 'Contract updated', contract.id, changes)
    db.commit()
    return serialize(contract)


@app.delete('/api/v1/contracts/{contract_id}')
def archive_contract(contract_id: str, user=Depends(current_user), db=Depends(get_db)):
    require_write(user)
    contract = get_contract(db, user, contract_id)
    contract.archived = True
    audit(db, user.org_id, user.id, 'Contract archived', contract.id)
    db.commit()
    return {'ok': True}


@app.post('/api/v1/documents/upload')
async def upload_documents(files: list[UploadFile] = File(...), contract_id: str = Form(''), department: str = Form('Legal'), semantic: bool = Form(False), user=Depends(current_user), db=Depends(get_db)):
    require_write(user)
    if len(files) > 10:
        raise HTTPException(422, 'Upload at most ten files at a time.')
    if contract_id and len(files) != 1:
        raise HTTPException(422, 'Upload one new version at a time.')
    results = []
    for file in files:
        content = await file.read(settings.max_upload_size_mb * 1024 * 1024 + 1)
        try:
            doc, duplicate = await run_in_threadpool(upload, db, user, file.filename or 'document', content, contract_id or None, department[:60])
        except DocumentError as exc:
            db.rollback()
            results.append({'filename': file.filename, 'error': str(exc)})
            continue
        if not duplicate:
            submit_job(doc.id, semantic)
        results.append({'document_id': doc.id, 'contract_id': doc.contract_id, 'filename': doc.filename, 'duplicate': duplicate, 'status': doc.status})
    return {'items': results}


@app.get('/api/v1/documents')
def document_list(page: int = Query(1, ge=1), user=Depends(current_user), db=Depends(get_db)):
    docs = db.scalars(select(Document).join(Contract).where(Contract.org_id == user.org_id, Contract.archived == False).order_by(Document.created_at.desc()).offset((page-1)*50).limit(50))
    return {'items': [serialize(d, ('storage_key',)) for d in docs]}


@app.get('/api/v1/documents/{document_id}')
def document_api(document_id: str, user=Depends(current_user), db=Depends(get_db)):
    return serialize(get_document(db, user, document_id), ('storage_key',))


@app.get('/api/v1/documents/{document_id}/download')
def download_document(document_id: str, user=Depends(current_user), db=Depends(get_db)):
    doc = get_document(db, user, document_id)
    audit(db, user.org_id, user.id, 'Document downloaded', doc.id)
    db.commit()
    from urllib.parse import quote
    return Response(read_document(doc.storage_key), media_type=doc.mime,
                    headers={'Content-Disposition': "attachment; filename*=UTF-8''" + quote(doc.filename, safe='')})


@app.get('/api/v1/documents/{document_id}/pages')
def document_pages(document_id: str, user=Depends(current_user), db=Depends(get_db)):
    get_document(db, user, document_id)
    audit(db, user.org_id, user.id, 'Document accessed', document_id)
    db.commit()
    return {'items': [serialize(p) for p in db.scalars(select(Page).where(Page.document_id == document_id).order_by(Page.number))]}


@app.get('/api/v1/documents/{document_id}/preview/{page_number}')
def preview_page(document_id: str, page_number: int, user=Depends(current_user), db=Depends(get_db)):
    doc=get_document(db,user,document_id)
    if doc.mime!='application/pdf':
        raise HTTPException(422,'Visual preview is available for PDFs. Other formats use logical text sections.')
    import pymupdf
    with pymupdf.open(stream=read_document(doc.storage_key), filetype='pdf') as pdf:
        if page_number<1 or page_number>len(pdf):
            raise HTTPException(404)
        image=pdf[page_number-1].get_pixmap(matrix=pymupdf.Matrix(1.3,1.3)).tobytes('png')
    audit(db,user.org_id,user.id,'Document page previewed',doc.id,{'page':page_number})
    db.commit()
    return Response(image,media_type='image/png')


@app.get('/api/v1/documents/{document_id}/sample-export')
def sample_export(document_id: str, format: Literal['pdf','docx']='pdf', user=Depends(current_user), db=Depends(get_db)):
    doc=get_document(db,user,document_id)
    contract=get_contract(db,user,doc.contract_id)
    if not contract.simulated:
        raise HTTPException(422,'Only simulated documents support synthetic format conversion. Download the preserved original for uploaded agreements.')
    pages=list(db.scalars(select(Page).where(Page.document_id==doc.id).order_by(Page.number)))
    content=render_sample('\n\n'.join(p.text for p in pages),format)
    mime='application/pdf' if format=='pdf' else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    return Response(content,media_type=mime,headers={'Content-Disposition':f'attachment; filename="simulated-agreement-v{doc.version}.{format}"'})


@app.post('/api/v1/contracts/{contract_id}/analyze')
def analyze(contract_id: str, semantic: bool = False, user=Depends(current_user), db=Depends(get_db)):
    require_write(user)
    get_contract(db, user, contract_id)
    doc = latest_document(db, contract_id)
    if not doc:
        raise HTTPException(422, 'Upload a document first.')
    submitted = submit_job(doc.id, semantic)
    return {'status': 'QUEUED' if submitted else 'ALREADY_RUNNING', 'document_id': doc.id}


@app.get('/api/v1/contracts/{contract_id}/analysis')
def analysis_status(contract_id: str, user=Depends(current_user), db=Depends(get_db)):
    get_contract(db, user, contract_id)
    return {'items': [serialize(r) for r in db.scalars(select(AnalysisRun).where(AnalysisRun.contract_id == contract_id).order_by(AnalysisRun.created_at.desc()))]}


@app.get('/api/v1/contracts/{contract_id}/clauses')
def contract_clauses(contract_id: str, user=Depends(current_user), db=Depends(get_db)):
    get_contract(db, user, contract_id)
    doc = latest_document(db, contract_id)
    return {'items': [serialize(c) for c in db.scalars(select(Clause).where(Clause.document_id == doc.id).order_by(Clause.start_offset))]} if doc else {'items': []}


@app.get('/api/v1/contracts/{contract_id}/risks')
def contract_risks(contract_id: str, user=Depends(current_user), db=Depends(get_db)):
    get_contract(db, user, contract_id)
    doc = latest_document(db, contract_id)
    return {'items': [serialize(f) for f in db.scalars(select(Finding).where(Finding.document_id == doc.id))]} if doc else {'items': []}


@app.get('/api/v1/contracts/{contract_id}/obligations')
def contract_obligations(contract_id: str, user=Depends(current_user), db=Depends(get_db)):
    get_contract(db, user, contract_id)
    return {'items': [serialize(o) for o in db.scalars(select(Obligation).join(Clause).where(Obligation.contract_id == contract_id, Clause.document_id.in_(latest_ids(db, user.org_id))))]}


class CompareInput(BaseModel):
    left_id: str
    right_id: str


@app.post('/api/v1/comparisons/contracts')
@app.post('/api/v1/comparisons/version')
def compare(data: CompareInput, user=Depends(current_user), db=Depends(get_db)):
    require_write(user)
    left, right = get_document(db, user, data.left_id), get_document(db, user, data.right_id)
    if left.id == right.id:
        raise HTTPException(422, 'Select two different documents.')
    if left.status in ['QUEUED', 'PROCESSING', 'FAILED'] or right.status in ['QUEUED', 'PROCESSING', 'FAILED']:
        raise HTTPException(409, 'Both documents must be extracted before comparison.')
    comparison = Comparison(org_id=user.org_id, left_id=left.id, right_id=right.id, results=compare_documents(db, left, right))
    db.add(comparison)
    db.flush()
    audit(db, user.org_id, user.id, 'Comparison executed', comparison.id)
    db.commit()
    return serialize(comparison)


@app.get('/api/v1/comparisons/{comparison_id}')
def comparison_api(comparison_id: str, user=Depends(current_user), db=Depends(get_db)):
    comparison = db.scalar(select(Comparison).where(Comparison.id == comparison_id, Comparison.org_id == user.org_id))
    if not comparison:
        raise HTTPException(404)
    return serialize(comparison)


class DecisionInput(BaseModel):
    status: Literal['Accepted', 'Rejected', 'Not applicable', 'Escalated', 'Pending review']
    severity: Literal['CRITICAL', 'HIGH', 'MEDIUM', 'LOW', 'INFORMATIONAL'] | None = None
    comment: str = Field('', max_length=5000)


@app.get('/api/v1/reviews')
def review_list(user=Depends(current_user), db=Depends(get_db)):
    return {'items': [serialize(f) for f in db.scalars(select(Finding).where(Finding.document_id.in_(latest_ids(db, user.org_id)), Finding.status == 'Pending review').limit(100))]}


@app.post('/api/v1/reviews/{finding_id}/decision')
def decide(finding_id: str, data: DecisionInput, user=Depends(current_user), db=Depends(get_db)):
    require_role(user, REVIEWERS)
    f = db.scalar(select(Finding).join(Contract).where(Finding.id == finding_id, Contract.org_id == user.org_id, Contract.archived == False))
    if not f:
        raise HTTPException(404)
    db.add(ReviewDecision(finding_id=f.id, reviewer_id=user.id, previous_status=f.status, status=data.status, severity=data.severity, comment=data.comment))
    f.status = data.status
    if data.severity:
        f.human_severity = data.severity
    audit(db, user.org_id, user.id, 'Finding reviewed', f.id, data.model_dump())
    db.commit()
    return serialize(f)


class CommentInput(BaseModel):
    comment: str = Field(min_length=1, max_length=5000)


@app.post('/api/v1/reviews/{finding_id}/comment')
def comment_finding(finding_id: str, data: CommentInput, user=Depends(current_user), db=Depends(get_db)):
    require_role(user, REVIEWERS)
    f = db.scalar(select(Finding).join(Contract).where(Finding.id == finding_id, Contract.org_id == user.org_id))
    if not f:
        raise HTTPException(404)
    db.add(ReviewDecision(finding_id=f.id, reviewer_id=user.id, previous_status=f.status, status=f.status, comment=data.comment))
    audit(db, user.org_id, user.id, 'Review comment added', f.id)
    db.commit()
    return {'ok': True}


class ObligationPatch(BaseModel):
    status: Literal['Upcoming', 'Due Soon', 'Overdue', 'Completed', 'Waived', 'Disputed', 'Requires Review'] | None = None
    owner: str | None = Field(None, max_length=200)
    due_date: date | None = None


@app.get('/api/v1/obligations')
def obligation_list(page: int = Query(1, ge=1), user=Depends(current_user), db=Depends(get_db)):
    return {'items': [serialize(o) for o in db.scalars(select(Obligation).join(Clause).where(Clause.document_id.in_(latest_ids(db, user.org_id))).offset((page-1)*50).limit(50))]}


@app.patch('/api/v1/obligations/{obligation_id}')
def update_obligation(obligation_id: str, data: ObligationPatch, user=Depends(current_user), db=Depends(get_db)):
    require_write(user)
    o = db.scalar(select(Obligation).join(Contract).where(Obligation.id == obligation_id, Contract.org_id == user.org_id, Contract.archived == False))
    if not o:
        raise HTTPException(404)
    for key, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(o, key, value.isoformat() if isinstance(value, date) else value)
    audit(db, user.org_id, user.id, 'Obligation updated', o.id, {'fields': list(data.model_fields_set)})
    db.commit()
    return serialize(o)


class ChatInput(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    contract_ids: list[str] = Field(default_factory=list, max_length=20)
    session_id: str | None = None
    semantic: bool = False


@app.post('/api/v1/chat/query')
def chat(data: ChatInput, user=Depends(current_user), db=Depends(get_db)):
    for cid in data.contract_ids:
        get_contract(db, user, cid)
    session = db.scalar(select(ChatSession).where(ChatSession.id == data.session_id, ChatSession.user_id == user.id)) if data.session_id else None
    if data.session_id and not session:
        raise HTTPException(404)
    citations = retrieve(db, user.org_id, data.question, data.contract_ids)
    # Extractive Q&A is always available and never fabricates a semantic answer.
    answer = 'I found the following source provisions relevant to your question. Read the exact quotations below; interpretation and applicability require human review.' if citations else 'The answer could not be verified from the available contracts. Try a more specific question or inspect the source documents.'
    method='extractive retrieval'
    if data.semantic and citations:
        try:
            from app.qa import answer_question
            answer, citations=answer_question(data.question,citations)
            method='AI interpretation with validated citations'
        except Exception:
            answer='AI synthesis is unavailable. The source provisions below were retrieved directly; no unsupported answer has been generated.'
    if not session:
        session = ChatSession(org_id=user.org_id, user_id=user.id, title=data.question[:200])
        db.add(session)
        db.flush()
    db.add(ChatMessage(session_id=session.id, question=data.question, answer=answer, citations=citations))
    audit(db, user.org_id, user.id, 'Contract evidence query executed', session.id, {'citations': len(citations)})
    db.commit()
    return {'answer': answer, 'citations': citations, 'session_id': session.id, 'method': method}


@app.get('/api/v1/chat/sessions')
def chat_sessions(user=Depends(current_user), db=Depends(get_db)):
    return {'items': [serialize(s) for s in db.scalars(select(ChatSession).where(ChatSession.user_id == user.id).order_by(ChatSession.created_at.desc()).limit(50))]}


@app.get('/api/v1/chat/sessions/{session_id}')
def chat_history(session_id: str, user=Depends(current_user), db=Depends(get_db)):
    session = db.scalar(select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user.id))
    if not session:
        raise HTTPException(404)
    return {'items': [serialize(m) for m in db.scalars(select(ChatMessage).where(ChatMessage.session_id == session.id).order_by(ChatMessage.created_at))]}


@app.get('/api/v1/audit/events')
def audit_events(page: int = Query(1, ge=1), user=Depends(current_user), db=Depends(get_db)):
    return {'items': [serialize(a) for a in db.scalars(select(Audit).where(Audit.org_id == user.org_id).order_by(Audit.created_at.desc()).offset((page-1)*50).limit(50))]}


@app.get('/api/v1/reports/{report_type}')
@app.get('/api/v1/reports/contract/{contract_id}')
def report(report_type: str = 'contract', contract_id: str | None = None, format: Literal['pdf', 'csv', 'xlsx', 'docx'] = 'pdf', user=Depends(current_user), db=Depends(get_db)):
    if contract_id:
        contract = get_contract(db, user, contract_id)
        doc = latest_document(db, contract_id)
        title = contract.title + ' — Review report'
        rows = [{'Section': 'Contract metadata', 'Detail': f'{k}: {v.get("value")}' if isinstance(v, dict) else f'{k}: {v}'} for k, v in contract.metadata_fields.items()]
        rows += [{'Section': f'{f.severity} · {f.title}', 'Detail': f.description + '\nEvidence: ' + '\n'.join(f"Page {e['page']}: {e['text']}" for e in f.evidence) + '\nMitigation: ' + f.mitigation + '\nReview: ' + f.status} for f in db.scalars(select(Finding).where(Finding.document_id == doc.id))] if doc else []
    elif report_type == 'risk-register':
        title = 'Portfolio risk register'
        rows = [{'Contract': t, 'Finding': f.title, 'Severity': f.severity, 'Human severity': f.human_severity, 'Type': f.kind, 'Evidence': '\n'.join(f"Page {e['page']}: {e['text']}" for e in f.evidence), 'Mitigation': f.mitigation, 'Status': f.status} for f, t in db.execute(select(Finding, Contract.title).join(Contract).where(Finding.document_id.in_(latest_ids(db, user.org_id))))]
    elif report_type == 'obligations':
        title = 'Obligation register'
        rows = [{'Contract': t, 'Obligation': o.description, 'Owner': o.owner, 'Timing': o.timing, 'Due date': o.due_date, 'Status': o.status} for o, t in db.execute(select(Obligation, Contract.title).join(Contract).join(Clause, Obligation.clause_id == Clause.id).where(Clause.document_id.in_(latest_ids(db, user.org_id))))]
    elif report_type == 'portfolio':
        title = 'Portfolio executive report'
        rows = [{'Contract': c.title, 'Type': c.kind, 'Department': c.department, 'Value': c.value, 'Currency': c.currency, 'Expiry': c.expiry_date, 'Risk score': c.score, 'Status': c.status} for c in db.scalars(filtered_contracts(user).order_by(Contract.score.desc()))]
    else:
        raise HTTPException(404, 'Report type not found.')
    content, mime = export_rows(title, rows, format)
    audit(db, user.org_id, user.id, 'Report generated', contract_id or report_type, {'format': format})
    db.commit()
    return Response(content, media_type=mime, headers={'Content-Disposition': f'attachment; filename="contractlens-report.{format}"'})


class PolicyInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    jurisdiction: Literal['All', 'United States', 'United Kingdom', 'India', 'European Union']
    required_categories: list[str] = Field(max_length=50)
    preferred_payment_days: int = Field(30, ge=1, le=365)


@app.post('/api/v1/settings/policy')
def policy_update(data: PolicyInput, user=Depends(current_user), db=Depends(get_db)):
    require_role(user, ADMINS | {'Legal Admin'})
    if any(c not in TAXONOMY for c in data.required_categories):
        raise HTTPException(422, 'Unknown clause category.')
    prev = db.scalar(select(Policy).where(Policy.org_id == user.org_id).order_by(Policy.version.desc()).limit(1))
    p = Policy(org_id=user.org_id, name=data.name, version=prev.version+1 if prev else 1, jurisdiction=data.jurisdiction, rules={'required_categories': data.required_categories, 'preferred_payment_days': data.preferred_payment_days})
    db.add(p)
    audit(db, user.org_id, user.id, 'Policy version created', p.name, {'version': p.version})
    db.commit()
    return {'ok': True, 'version': p.version}


class MemberInput(BaseModel):
    name: str = Field(min_length=2,max_length=120)
    email: str = Field(min_length=3,max_length=254)
    password: str = Field(min_length=12,max_length=200)
    role: str


@app.post('/api/v1/settings/members')
def create_member(data: MemberInput, user=Depends(current_user), db=Depends(get_db)):
    require_role(user,ADMINS)
    if data.role not in ROLES or data.role=='Super Admin':
        raise HTTPException(422,'Select a valid organization role.')
    email=data.email.strip().lower()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):
        raise HTTPException(422,'Enter a valid email address.')
    if db.scalar(select(User.id).where(User.email==email)):
        raise HTTPException(409,'That account already exists.')
    member=User(org_id=user.org_id,email=email,name=data.name,role=data.role,password_hash=hasher.hash(data.password))
    db.add(member);db.flush()
    audit(db,user.org_id,user.id,'Workspace member created',member.id,{'role':data.role})
    db.commit()
    return serialize(member,('password_hash','session_version'))


@app.get('/api/v1/demo/{scenario}/sample')
def sample_document(scenario: int, format: Literal['pdf', 'docx', 'txt'] = 'pdf', user=Depends(current_user)):
    if scenario < 1 or scenario > 25:
        raise HTTPException(404)
    text = contract_text(scenario-1, ['Master Service Agreement', 'SaaS Agreement', 'Vendor Agreement', 'Data Processing Agreement'][scenario % 4])
    content = text.encode() if format == 'txt' else render_sample(text, format)
    mime = 'application/pdf' if format == 'pdf' else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' if format == 'docx' else 'text/plain'
    return Response(content, media_type=mime, headers={'Content-Disposition': f'attachment; filename="simulated-scenario-{scenario}.{format}"'})


PAGE_NAMES = {'dashboard': ('Executive overview', 'A clear view of every agreement, obligation and risk.'), 'contracts': ('Contract library', 'Your agreements. Organized, searchable, connected.'), 'upload': ('Upload contracts', 'Turn your documents into actionable contract intelligence.'), 'clauses': ('Clause explorer', 'Every provision, connected to its original evidence.'), 'risks': ('Risk register', 'Prioritize exposure. Understand the evidence. Take action.'), 'obligations': ('Obligation tracker', 'Stay ahead of the commitments that matter.'), 'compare': ('Contract comparison', 'See what changed and understand the commercial impact.'), 'assistant': ('Contract assistant', 'Ask your portfolio. Get answers grounded in evidence.'), 'reviews': ('Legal review center', 'Human judgment, supported by traceable intelligence.'), 'reports': ('Reports & exports', 'Bring the full picture to your next conversation.'), 'demo': ('Demo center', 'Explore 25 scenarios through real, simulated agreements.'), 'settings': ('Workspace settings', 'Configure your organization’s review baseline.'), 'audit': ('Activity & audit', 'A traceable record of decisions and document activity.'), 'analytics': ('Portfolio analytics', 'Understand the shape of your contract portfolio.')}


@app.get('/login', response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request=request, name='login.html', context={'demo_enabled': settings.seed_demo and settings.app_env != 'production'})


@app.get('/', response_class=HTMLResponse)
def root():
    return RedirectResponse('/dashboard', status_code=303)


@app.get('/contracts/{contract_id}', response_class=HTMLResponse)
def contract_page(request: Request, contract_id: str, document: str = '', db=Depends(get_db)):
    try:
        user = current_user(request, db)
    except HTTPException:
        return RedirectResponse('/login', status_code=303)
    contract = get_contract(db, user, contract_id)
    docs = list(db.scalars(select(Document).where(Document.contract_id == contract_id).order_by(Document.version.desc())))
    doc = next((d for d in docs if d.id == document), docs[0] if docs else None)
    clauses = list(db.scalars(select(Clause).where(Clause.document_id == doc.id).order_by(Clause.start_offset))) if doc else []
    findings = list(db.scalars(select(Finding).where(Finding.document_id == doc.id))) if doc else []
    obs = list(db.scalars(select(Obligation).join(Clause).where(Clause.document_id == doc.id))) if doc else []
    runs = list(db.scalars(select(AnalysisRun).where(AnalysisRun.document_id == doc.id).order_by(AnalysisRun.created_at.desc()))) if doc else []
    pages = list(db.scalars(select(Page).where(Page.document_id == doc.id).order_by(Page.number))) if doc else []
    context = {'user': user, 'org': db.get(Organization, user.org_id), 'page': 'detail', 'title': contract.title, 'subtitle': contract.kind, 'contract': contract, 'documents': docs, 'document': doc, 'clauses': clauses, 'findings': findings, 'obligations': obs, 'pages': pages, 'runs': runs, 'reviewer': user.role in REVIEWERS}
    return templates.TemplateResponse(request=request, name='detail.html', context=context)


@app.get('/{page}', response_class=HTMLResponse)
def page_view(request: Request, page: str, q: str = '', severity: str = '', department: str = '', status: str = '', kind: str = '', since: str = '', p: int = Query(1, ge=1), db=Depends(get_db)):
    if page not in PAGE_NAMES:
        raise HTTPException(404)
    try:
        user = current_user(request, db)
    except HTTPException:
        return RedirectResponse('/login', status_code=303)
    title, subtitle = PAGE_NAMES[page]
    context = {'page': page, 'title': title, 'subtitle': subtitle, 'user': user, 'org': db.get(Organization, user.org_id), 'q': q, 'severity': severity, 'department': department, 'status': status, 'kind': kind, 'since': since, 'pagination': p, 'reviewer': user.role in REVIEWERS}
    if page in ('dashboard', 'analytics'):
        context['stats'] = dashboard(db, user, department, since)
    if page in ('contracts', 'assistant', 'compare', 'demo'):
        stmt = filtered_contracts(user, q, department, status, kind)
        context['total'] = db.scalar(select(func.count()).select_from(stmt.subquery()))
        context['contracts'] = list(db.scalars(stmt.order_by(Contract.created_at.desc()).offset((p-1)*20).limit(20))) if page == 'contracts' else list(db.scalars(stmt.order_by(Contract.title).limit(500)))
    if page in ('risks', 'reviews'):
        stmt = select(Finding, Contract.title).join(Contract).where(Finding.document_id.in_(latest_ids(db, user.org_id)))
        if severity:
            stmt = stmt.where(Finding.severity == severity)
        if q:
            stmt = stmt.where(or_(Finding.title.ilike('%'+q+'%'), Contract.title.ilike('%'+q+'%'),Finding.category.ilike('%'+q+'%')))
        if status or page == 'reviews':
            stmt = stmt.where(Finding.status == (status or 'Pending review'))
        context['total'] = db.scalar(select(func.count()).select_from(stmt.subquery()))
        context['findings'] = list(db.execute(stmt.order_by(Finding.created_at.desc()).offset((p-1)*20).limit(20)))
        context['severity_counts'] = dict(db.execute(select(Finding.severity, func.count()).where(Finding.document_id.in_(latest_ids(db, user.org_id))).group_by(Finding.severity)).all())
        matrix={}
        for category,level,count in db.execute(select(Finding.category,Finding.severity,func.count()).where(Finding.document_id.in_(latest_ids(db,user.org_id))).group_by(Finding.category,Finding.severity)):
            matrix.setdefault(category,{})[level]=count
        context['risk_matrix']=matrix
    if page == 'clauses':
        stmt = select(Clause, Contract.title).join(Contract).where(Clause.document_id.in_(latest_ids(db, user.org_id)))
        if q:
            stmt = stmt.where(Clause.text.ilike('%'+q+'%'))
        if kind:
            stmt = stmt.where(Clause.category == kind)
        context['total'] = db.scalar(select(func.count()).select_from(stmt.subquery()))
        context['clauses'] = list(db.execute(stmt.order_by(Clause.created_at.desc()).offset((p-1)*20).limit(20)))
    if page == 'obligations':
        stmt = select(Obligation, Contract.title).join(Contract).join(Clause, Obligation.clause_id == Clause.id).where(Clause.document_id.in_(latest_ids(db, user.org_id)))
        if q:
            stmt = stmt.where(Obligation.description.ilike('%'+q+'%'))
        if status:
            stmt = stmt.where(Obligation.status == status)
        context['total'] = db.scalar(select(func.count()).select_from(stmt.subquery()))
        context['obligations'] = list(db.execute(stmt.order_by(Obligation.due_date.asc().nullslast()).offset((p-1)*20).limit(20)))
    if page == 'compare':
        context['documents'] = list(db.execute(select(Document, Contract.title).join(Contract).where(Contract.org_id == user.org_id, Contract.archived == False).order_by(Contract.title, Document.version)))
    if page == 'demo':
        context['scenarios'] = SCENARIOS
        scenario_contracts=list(db.scalars(select(Contract).where(Contract.org_id==user.org_id,Contract.simulated==True,Contract.archived==False).order_by(Contract.created_at)))
        context['scenario_contracts']={}
        for c in scenario_contracts:
            context['scenario_contracts'].setdefault(c.demo_scenario,c.id)
    if page == 'audit':
        context['events'] = list(db.execute(select(Audit, User.name).outerjoin(User, Audit.user_id == User.id).where(Audit.org_id == user.org_id).order_by(Audit.created_at.desc()).offset((p-1)*50).limit(50)))
    if page == 'settings':
        context['credential_source'] = 'Supabase Vault' if settings.openai_key_source == 'vault' else 'Server environment'
        context['policy'] = db.scalar(select(Policy).where(Policy.org_id == user.org_id).order_by(Policy.version.desc()).limit(1))
        context['ai_configured'] = bool(settings.openai_api_key and settings.openai_model)
        context['db_kind'] = engine.dialect.name
        context['users'] = list(db.scalars(select(User).where(User.org_id == user.org_id)))
    context['taxonomy'] = list(TAXONOMY)
    return templates.TemplateResponse(request=request, name='pages.html', context=context)
