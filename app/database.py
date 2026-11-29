from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import create_engine, event, String, DateTime, ForeignKey, JSON, Text, Integer, Float, UniqueConstraint, CheckConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.engine import URL, make_url
from app.config import settings


def uid():
    return str(uuid4())


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Record:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Organization(Record, Base):
    __tablename__ = 'organizations'
    name: Mapped[str] = mapped_column(String(200))


class User(Record, Base):
    __tablename__ = 'users'
    org_id: Mapped[str] = mapped_column(ForeignKey('organizations.id'), index=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(40), default='Contract Manager')
    session_version: Mapped[int] = mapped_column(Integer, default=0)


class Contract(Record, Base):
    __tablename__ = 'contracts'
    org_id: Mapped[str] = mapped_column(ForeignKey('organizations.id'), index=True)
    title: Mapped[str] = mapped_column(String(300))
    counterparty: Mapped[str | None] = mapped_column(String(200), nullable=True)
    kind: Mapped[str] = mapped_column(String(100), default='Unclassified')
    department: Mapped[str] = mapped_column(String(60), default='Legal')
    status: Mapped[str] = mapped_column(String(40), default='Pending review', index=True)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str | None] = mapped_column(String(8), nullable=True)
    effective_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    expiry_date: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)
    score: Mapped[int] = mapped_column(Integer, default=0)
    simulated: Mapped[bool] = mapped_column(default=False)
    demo_scenario: Mapped[int | None] = mapped_column(Integer, nullable=True)
    archived: Mapped[bool] = mapped_column(default=False)
    metadata_fields: Mapped[dict] = mapped_column(JSON, default=dict)
    __table_args__ = (CheckConstraint('score >= 0 AND score <= 100'),)


class Document(Record, Base):
    __tablename__ = 'contract_documents'
    contract_id: Mapped[str] = mapped_column(ForeignKey('contracts.id'), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(120))
    size: Mapped[int] = mapped_column(Integer)
    checksum: Mapped[str] = mapped_column(String(64), index=True)
    storage_key: Mapped[str] = mapped_column(String(100))
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(30), default='UPLOADED')
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploaded_by: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    __table_args__ = (UniqueConstraint('contract_id', 'version'),)


class Page(Record, Base):
    __tablename__ = 'document_pages'
    document_id: Mapped[str] = mapped_column(ForeignKey('contract_documents.id'), index=True)
    number: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    method: Mapped[str] = mapped_column(String(30), default='native')
    __table_args__ = (UniqueConstraint('document_id', 'number'),)


class Clause(Record, Base):
    __tablename__ = 'clauses'
    contract_id: Mapped[str] = mapped_column(ForeignKey('contracts.id'), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey('contract_documents.id'), index=True)
    category: Mapped[str] = mapped_column(String(100), index=True)
    title: Mapped[str] = mapped_column(String(300))
    number: Mapped[str] = mapped_column(String(40))
    text: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text, default='')
    page: Mapped[int] = mapped_column(Integer)
    end_page: Mapped[int] = mapped_column(Integer)
    start_offset: Mapped[int] = mapped_column(Integer)
    end_offset: Mapped[int] = mapped_column(Integer)
    confidence: Mapped[float] = mapped_column(Float, default=.85)
    method: Mapped[str] = mapped_column(String(40), default='deterministic-v1')


class Finding(Record, Base):
    __tablename__ = 'risk_findings'
    contract_id: Mapped[str] = mapped_column(ForeignKey('contracts.id'), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey('contract_documents.id'), index=True)
    clause_id: Mapped[str | None] = mapped_column(ForeignKey('clauses.id'), nullable=True)
    kind: Mapped[str] = mapped_column(String(30), default='risk')
    category: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(300))
    severity: Mapped[str] = mapped_column(String(20), index=True)
    description: Mapped[str] = mapped_column(Text)
    evidence: Mapped[list] = mapped_column(JSON, default=list)
    mitigation: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, default=.9)
    factors: Mapped[dict] = mapped_column(JSON, default=dict)
    source: Mapped[str] = mapped_column(String(30), default='rule-v1')
    status: Mapped[str] = mapped_column(String(30), default='Pending review')
    human_severity: Mapped[str | None] = mapped_column(String(20), nullable=True)


class Obligation(Record, Base):
    __tablename__ = 'obligations'
    contract_id: Mapped[str] = mapped_column(ForeignKey('contracts.id'), index=True)
    clause_id: Mapped[str] = mapped_column(ForeignKey('clauses.id'))
    description: Mapped[str] = mapped_column(Text)
    owner: Mapped[str] = mapped_column(String(200), default='Unassigned')
    timing: Mapped[str] = mapped_column(Text)
    due_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    frequency: Mapped[str] = mapped_column(String(40), default='Conditional')
    status: Mapped[str] = mapped_column(String(30), default='Requires Review')
    evidence: Mapped[dict] = mapped_column(JSON)


class ReviewDecision(Record, Base):
    __tablename__ = 'review_decisions'
    finding_id: Mapped[str] = mapped_column(ForeignKey('risk_findings.id'), index=True)
    reviewer_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    previous_status: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(30))
    severity: Mapped[str | None] = mapped_column(String(20), nullable=True)
    comment: Mapped[str] = mapped_column(Text, default='')


class AnalysisRun(Record, Base):
    __tablename__ = 'analysis_runs'
    contract_id: Mapped[str] = mapped_column(ForeignKey('contracts.id'), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey('contract_documents.id'))
    status: Mapped[str] = mapped_column(String(30), default='QUEUED')
    steps: Mapped[list] = mapped_column(JSON, default=list)
    model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    prompt_version: Mapped[str] = mapped_column(String(30), default='contract-intel-v1')
    schema_version: Mapped[str] = mapped_column(String(10), default='1')
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Comparison(Record, Base):
    __tablename__ = 'contract_comparisons'
    org_id: Mapped[str] = mapped_column(ForeignKey('organizations.id'), index=True)
    left_id: Mapped[str] = mapped_column(ForeignKey('contract_documents.id'))
    right_id: Mapped[str] = mapped_column(ForeignKey('contract_documents.id'))
    results: Mapped[list] = mapped_column(JSON)


class Audit(Record, Base):
    __tablename__ = 'audit_logs'
    org_id: Mapped[str] = mapped_column(ForeignKey('organizations.id'), index=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    action: Mapped[str] = mapped_column(String(100))
    target: Mapped[str] = mapped_column(String(100))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)


class Policy(Record, Base):
    __tablename__ = 'risk_policies'
    org_id: Mapped[str] = mapped_column(ForeignKey('organizations.id'), index=True)
    name: Mapped[str] = mapped_column(String(120))
    version: Mapped[int] = mapped_column(Integer, default=1)
    jurisdiction: Mapped[str] = mapped_column(String(50), default='All')
    kind: Mapped[str] = mapped_column(String(100), default='All')
    rules: Mapped[dict] = mapped_column(JSON)
    authority_type: Mapped[str] = mapped_column(String(60), default='Internal organizational policy')


class ChatSession(Record, Base):
    __tablename__ = 'chat_sessions'
    org_id: Mapped[str] = mapped_column(ForeignKey('organizations.id'), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    title: Mapped[str] = mapped_column(String(200))


class ChatMessage(Record, Base):
    __tablename__ = 'chat_messages'
    session_id: Mapped[str] = mapped_column(ForeignKey('chat_sessions.id'), index=True)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    citations: Mapped[list] = mapped_column(JSON)


class AgentExecution(Record, Base):
    __tablename__ = 'agent_execution_logs'
    run_id: Mapped[str] = mapped_column(ForeignKey('analysis_runs.id'), index=True)
    node: Mapped[str] = mapped_column(String(60))
    state: Mapped[dict] = mapped_column(JSON)
    validation_status: Mapped[str] = mapped_column(String(30), default='VALIDATED')


class Embedding(Record, Base):
    __tablename__ = 'document_embeddings'
    clause_id: Mapped[str] = mapped_column(ForeignKey('clauses.id'), unique=True)
    model: Mapped[str] = mapped_column(String(120))
    vector: Mapped[list] = mapped_column(JSON)


def make_engine(url):
    url = make_url(url) if isinstance(url, str) else url
    if url.drivername in ('postgres', 'postgresql'):
        url = url.set(drivername='postgresql+psycopg')
    connect_args = {'check_same_thread': False} if url.get_backend_name() == 'sqlite' else {'connect_timeout': 15, 'prepare_threshold': None}
    engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True, pool_recycle=300, hide_parameters=True)
    if engine.dialect.name == 'sqlite':
        @event.listens_for(engine, 'connect')
        def pragmas(connection, _):
            connection.execute('PRAGMA foreign_keys=ON')
            connection.execute('PRAGMA journal_mode=WAL')
    return engine


def database_url(config=settings):
    raw = config.supabase_database_url or config.database_url
    if not raw and config.database_user and not config.supabase_url:
        raw = URL.create('postgresql+psycopg', username=config.database_user, password=config.database_password, host=config.database_host, port=config.database_port, database=config.database_name, query={'sslmode': config.database_sslmode})
    if not raw:
        raise RuntimeError('Set SUPABASE_DATABASE_URL to the PostgreSQL connection URI from Supabase Connect. API keys cannot authenticate a PostgreSQL connection.')
    try:
        url = make_url(raw) if isinstance(raw, str) else raw
        backend = url.get_backend_name()
    except Exception:
        raise RuntimeError('Invalid database URI. Check SUPABASE_DATABASE_URL without logging its value.') from None
    if backend == 'sqlite':
        if config.app_env != 'test':
            raise RuntimeError('SQLite is allowed only with APP_ENV=test. Configure Supabase PostgreSQL for the application.')
    elif backend in ('postgres', 'postgresql'):
        url = url.set(drivername='postgresql+psycopg')
        if config.supabase_database_url or config.supabase_url or 'supabase' in (url.host or ''):
            url = url.update_query_dict({'sslmode': 'require'})
    else:
        raise RuntimeError('Only PostgreSQL is supported for the application.')
    return url


engine = make_engine(database_url())
SessionLocal = sessionmaker(engine, expire_on_commit=False)


@event.listens_for(Audit, 'before_update')
@event.listens_for(Audit, 'before_delete')
def immutable_audit(*_):
    raise ValueError('Audit events are immutable')
