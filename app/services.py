from pathlib import Path
from datetime import date, timedelta
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
import hashlib
import difflib
import re
from sqlalchemy import select, func
from app.database import SessionLocal, Contract, Document, Page, Clause, Finding, Obligation, AnalysisRun, AgentExecution, Audit, Policy, now
from app.config import ROOT, settings
from app.processing import extract_pages, segment_clauses, extract_metadata, validate_file, DocumentError
from app.intelligence import analysis_graph, SEVERITIES

executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='contractlens-job')
active_jobs = set()
job_lock = Lock()


def audit(db, org_id, user_id, action, target, detail=None):
    db.add(Audit(org_id=org_id, user_id=user_id, action=action, target=str(target), detail=detail or {}))


def storage_dir():
    path = Path(settings.upload_dir)
    if not path.is_absolute():
        path = ROOT / path
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


def stored_path(key):
    path = (storage_dir() / key).resolve()
    if path.parent != storage_dir() or not re.fullmatch(r'[a-f0-9-]+\.(pdf|docx|txt|xlsx)', key):
        raise ValueError('Invalid storage reference')
    return path


def latest_document(db, contract_id):
    return db.scalar(select(Document).where(Document.contract_id == contract_id).order_by(Document.version.desc()).limit(1))


def latest_ids(db, org_id):
    max_version = select(Document.contract_id, func.max(Document.version).label('v')).group_by(Document.contract_id).subquery()
    return select(Document.id).join(max_version, (Document.contract_id == max_version.c.contract_id) & (Document.version == max_version.c.v)).join(Contract).where(Contract.org_id == org_id, Contract.archived == False)


def upload(db, user, filename, content, contract_id=None, department='Legal'):
    from app.database import uid
    ext, mime = validate_file(filename, content)
    checksum = hashlib.sha256(content).hexdigest()
    duplicate = db.scalar(select(Document).join(Contract).where(Contract.org_id == user.org_id, Document.checksum == checksum))
    if duplicate:
        return duplicate, True
    if contract_id:
        contract = db.scalar(select(Contract).where(Contract.id == contract_id, Contract.org_id == user.org_id, Contract.archived == False).with_for_update())
        if not contract:
            raise DocumentError('Contract not found.')
    else:
        contract = Contract(org_id=user.org_id, title=Path(filename).stem[:300], department=department)
        db.add(contract)
        db.flush()
    current = latest_document(db, contract.id)
    key = uid() + ext
    stored_path(key).write_bytes(content)
    doc = Document(contract_id=contract.id, filename=Path(filename.replace('\\', '/')).name[:255], mime=mime, size=len(content), checksum=checksum, storage_key=key, version=current.version+1 if current else 1, status='QUEUED', uploaded_by=user.id)
    db.add(doc)
    db.flush()
    audit(db, user.org_id, user.id, 'Document uploaded', doc.id, {'version': doc.version})
    db.commit()
    return doc, False


def clause_data(c):
    return {k: getattr(c, k) for k in ('id', 'category', 'title', 'number', 'text', 'page', 'end_page', 'start_offset', 'end_offset', 'confidence')}


def process_document(document_id, use_ai=False):
    with SessionLocal() as db:
        doc = db.get(Document, document_id)
        if not doc:
            return
        contract = db.get(Contract, doc.contract_id)
        run = AnalysisRun(contract_id=contract.id, document_id=doc.id, status='PROCESSING')
        db.add(run)
        doc.status = 'PROCESSING'
        db.commit()
        try:
            # Re-analysis reuses preserved evidence and does not overwrite original findings or decisions.
            existing = list(db.scalars(select(Clause).where(Clause.document_id == doc.id)))
            if existing:
                clauses = [clause_data(c) for c in existing]
                pages = [{'number': p.number, 'text': p.text, 'method': p.method} for p in db.scalars(select(Page).where(Page.document_id == doc.id).order_by(Page.number))]
            else:
                pages = extract_pages(doc.filename, stored_path(doc.storage_key).read_bytes())
                for page in pages:
                    db.add(Page(document_id=doc.id, **page))
                clauses = []
                for data in segment_clauses(pages):
                    if any(p['method'] == 'gpt-ocr' and data['page'] <= p['number'] <= data['end_page'] for p in pages):
                        data['confidence'] = .65
                        data['method'] = 'gpt-ocr-needs-verification'
                    clause = Clause(contract_id=contract.id, document_id=doc.id, **data)
                    db.add(clause)
                    db.flush()
                    clauses.append(clause_data(clause))
                doc.status = 'EXTRACTED'
                db.commit()
            metadata = extract_metadata(pages)
            if latest_document(db, contract.id).id == doc.id:
                override=contract.metadata_fields.get('classification_override')
                contract.metadata_fields = {**metadata,**({'classification_override':override} if override else {})}
                contract.kind = override or metadata['kind']
                for key in ('counterparty', 'effective_date', 'expiry_date'):
                    setattr(contract, key, metadata[key]['value'])
                amount = metadata['value']['value']
                if amount:
                    contract.currency = amount[:3]
                    contract.value = float(re.sub(r'[^\d.]', '', amount))
            policy = db.scalar(select(Policy).where(Policy.org_id == contract.org_id).order_by(Policy.version.desc()).limit(1))
            doc.status = 'ANALYZING'
            db.commit()
            initial = {'clauses': clauses, 'kind': contract.kind, 'policy': policy.rules if policy else {}, 'use_ai': use_ai, 'findings': [], 'obligations': [], 'steps': []}
            for snapshot in analysis_graph.stream(initial, stream_mode='values'):
                result = snapshot
                node = snapshot['steps'][-1] if snapshot['steps'] else 'Document intelligence'
                db.add(AgentExecution(run_id=run.id, node=node[:60], state={'clause_ids': [c['id'] for c in clauses], 'finding_count': len(snapshot['findings']), 'obligation_count': len(snapshot['obligations']), 'steps': snapshot['steps'], 'schema_version': '1'}))
                db.commit()
            existing_fingerprints = {(f.source, f.title, f.clause_id) for f in db.scalars(select(Finding).where(Finding.document_id == doc.id))}
            for f in result['findings']:
                if (f['source'], f['title'], f['clause_id']) not in existing_fingerprints:
                    db.add(Finding(contract_id=contract.id, document_id=doc.id, **f))
            for o in result['obligations']:
                timing=re.search(r'(\d+)\s+days\s+before\s+(?:expiration|expiry)',o['timing'],re.I)
                if timing and contract.expiry_date:
                    try:
                        due=date.fromisoformat(contract.expiry_date)-timedelta(days=int(timing.group(1)))
                        o['due_date']=due.isoformat()
                        o['status']='Overdue' if due<date.today() else 'Due Soon' if due<=date.today()+timedelta(days=30) else 'Upcoming'
                    except ValueError:
                        pass
                exists = db.scalar(select(Obligation.id).where(Obligation.clause_id == o['clause_id'], Obligation.description == o['description']))
                if not exists:
                    db.add(Obligation(contract_id=contract.id, **o))
            # AI interpretation is kept separate; deterministic score is explainable and bounded.
            factors = [sum(f['factors'].values()) for f in result['findings'] if f['source'] != 'openai-semantic-v1']
            if latest_document(db, contract.id).id == doc.id:
                contract.score = min(100, sum(sorted(factors, reverse=True)[:4]))
            doc.status = 'NEEDS_REVIEW' if result['findings'] else 'COMPLETED'
            doc.error = None
            run.status = doc.status
            run.steps = ['Document classification', 'Text extraction and segmentation', 'Metadata and clause extraction'] + result['steps']
            if use_ai:
                run.model = settings.openai_model or None
            run.completed_at = now()
            audit(db, contract.org_id, doc.uploaded_by, 'Contract analyzed', contract.id, {'document_id': doc.id, 'findings': len(result['findings']), 'evidence_validation': 'passed'})
            db.commit()
            if settings.vector_search_enabled:
                try:
                    from app.retrieval import index_embeddings
                    index_embeddings(db, clauses)
                except Exception:
                    db.rollback()  # Lexical retrieval remains available when indexing is unavailable.
        except Exception as exc:
            db.rollback()
            doc = db.get(Document, document_id)
            doc.status = 'FAILED'
            doc.error = str(exc) if isinstance(exc, DocumentError) else 'Processing failed. Retry analysis; check server dependencies and configuration.'
            run = db.get(AnalysisRun, run.id)
            if run:
                run.status = 'FAILED'
                run.completed_at = now()
            db.commit()


def submit_job(document_id, use_ai=False):
    with job_lock:
        if document_id in active_jobs:
            return False
        active_jobs.add(document_id)
    def execute():
        try:
            process_document(document_id, use_ai)
        finally:
            with job_lock:
                active_jobs.discard(document_id)
    executor.submit(execute)
    return True


def compare_documents(db, left, right):
    left_clauses = list(db.scalars(select(Clause).where(Clause.document_id == left.id).order_by(Clause.start_offset)))
    right_clauses = list(db.scalars(select(Clause).where(Clause.document_id == right.id).order_by(Clause.start_offset)))
    remaining = right_clauses.copy()
    result = []
    for a in left_clauses:
        candidates = [b for b in remaining if b.category == a.category]
        b = max(candidates, key=lambda b: difflib.SequenceMatcher(None, a.text, b.text).ratio(), default=None)
        if b:
            remaining.remove(b)
        status = 'Deleted' if b is None else ('Unchanged' if a.text == b.text else 'Modified')
        if status != 'Unchanged':
            result.append(comparison_row(a, b, status))
    result += [comparison_row(None, b, 'Added') for b in remaining]
    return result


def comparison_row(a, b, status):
    left, right = a.text if a else '', b.text if b else ''
    a_tokens, b_tokens = left.split(), right.split()
    ops = difflib.SequenceMatcher(None, a_tokens, b_tokens).get_opcodes()
    changes = [{'operation': op, 'before': ' '.join(a_tokens[i:j]), 'after': ' '.join(b_tokens[k:l])} for op, i, j, k, l in ops if op != 'equal']
    nums = lambda text: re.findall(r'\b(?:USD|EUR|INR|GBP)?\s*\d+(?:[,.]\d+)*\b', text)
    return {'category': (a or b).category, 'status': status, 'left': left, 'right': right, 'left_page': a.page if a else None, 'right_page': b.page if b else None, 'changes': changes, 'numbers_changed': nums(left) != nums(right), 'risk_impact': 'Commercial terms changed; review scope and related protections.' if nums(left) != nums(right) else 'Review the changed allocation of rights and obligations.'}


def retrieve(db, org_id, question, contract_ids=None, limit=6):
    from app.retrieval import hybrid_retrieve
    return hybrid_retrieve(db, org_id, question, contract_ids, limit)


def lexical_retrieve(db, org_id, question, contract_ids=None, limit=6):
    # Authorization is applied in SQL before text is considered for ranking.
    stmt = select(Clause, Contract.title).join(Contract).where(Contract.org_id == org_id, Contract.archived == False, Clause.document_id.in_(latest_ids(db, org_id)))
    if contract_ids:
        stmt = stmt.where(Clause.contract_id.in_(contract_ids))
    words = set(re.findall(r'[a-z]{3,}', question.lower())) - {'what', 'does', 'this', 'the', 'are', 'our', 'contract', 'agreement', 'which', 'have', 'with', 'from', 'that', 'can', 'who', 'how', 'explain', 'there', 'contain', 'under'}
    synonyms = {'termination': ['terminate', 'termination'], 'renew': ['renewal', 'automatically'], 'liability': ['liability', 'uncapped', 'unlimited'], 'payment': ['payable', 'payment', 'invoices'], 'owns': ['ownership', 'intellectual', 'owns'], 'data': ['data', 'processing', 'privacy']}
    expanded = set(words)
    for key, terms in synonyms.items():
        if any(key in w for w in words):
            expanded.update(terms)
    if not expanded:
        return []
    from sqlalchemy import or_
    predicates = [Clause.text.ilike('%' + w + '%') for w in expanded]
    if db.bind.dialect.name == 'postgresql':
        predicates.append(func.to_tsvector('english', Clause.text).op('@@')(func.websearch_to_tsquery('english', question)))
    stmt = stmt.where(or_(*predicates))
    ranked = []
    for c, title in db.execute(stmt.limit(1000)):
        score = sum(2 if w in c.category.lower() else 1 for w in expanded if w in c.text.lower())
        if score:
            ranked.append((score, {**evidence_dict(c), 'contract_id': c.contract_id, 'contract_title': title, 'category': c.category}))
    return [v for _, v in sorted(ranked, key=lambda x: x[0], reverse=True)[:limit]]


def evidence_dict(c):
    return {'clause_id': c.id, 'page': c.page, 'text': c.text}
