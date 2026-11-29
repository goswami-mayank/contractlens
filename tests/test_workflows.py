from fastapi.testclient import TestClient
from sqlalchemy import select, func
from app.main import app
from app.database import User, Contract, Document, Clause, Finding, Obligation, ReviewDecision, Audit, AnalysisRun
from app.services import process_document, compare_documents
from app.reports import export_rows
from app.demo import render_sample
from conftest import register, token
from test_processing import TEXT


def ingest(client,workspace,monkeypatch,text=TEXT,contract_id=''):
    monkeypatch.setattr('app.main.submit_job',lambda *args: True)
    response=client.post('/api/v1/documents/upload',headers=token(client),files=[('files',('agreement.txt',text.encode(),'text/plain'))],data={'contract_id':contract_id})
    assert response.status_code==200,response.text
    item=response.json()['items'][0]
    assert 'error' not in item,item
    process_document(item['document_id'])
    return item


def test_full_upload_analyze_review_report_flow(client,workspace,monkeypatch):
    register(client)
    item=ingest(client,workspace,monkeypatch)
    cid=item['contract_id']
    r=client.get(f'/api/v1/contracts/{cid}/risks');assert r.status_code==200
    findings=r.json()['items'];assert len(findings)>2
    f=next(f for f in findings if f['severity']=='CRITICAL')
    original=f['severity']
    response=client.post(f"/api/v1/reviews/{f['id']}/decision",headers=token(client),json={'status':'Accepted','severity':'MEDIUM','comment':'Cap scope confirmed for negotiation.'})
    assert response.status_code==200,response.text
    assert response.json()['severity']==original and response.json()['human_severity']=='MEDIUM'
    with workspace() as db:
        assert db.scalar(select(func.count()).select_from(ReviewDecision))==1
        assert db.scalar(select(func.count()).select_from(Audit).where(Audit.action=='Finding reviewed'))==1
    html=client.get(f'/contracts/{cid}')
    assert html.status_code==200 and 'Clause intelligence' in html.text
    for fmt,magic in [('pdf',b'%PDF'),('xlsx',b'PK'),('docx',b'PK'),('csv',b'\xef\xbb\xbf')]:
        r=client.get(f'/api/v1/reports/contract/{cid}?format={fmt}')
        assert r.status_code==200,r.text[:100]
        assert r.content.startswith(magic)


def test_duplicate_detection_is_checksum_based(client,workspace,monkeypatch):
    register(client);item=ingest(client,workspace,monkeypatch)
    response=client.post('/api/v1/documents/upload',headers=token(client),files={'files':('different-name.txt',TEXT.encode(),'text/plain')})
    duplicate=response.json()['items'][0]
    assert duplicate['duplicate'] and duplicate['document_id']==item['document_id']
    with workspace() as db:
        assert db.scalar(select(func.count()).select_from(Document))==1


def test_version_compare_and_idempotent_reanalysis(client,workspace,monkeypatch):
    register(client);a=ingest(client,workspace,monkeypatch)
    b=ingest(client,workspace,monkeypatch,TEXT.replace('within 30 days','within 45 days'),a['contract_id'])
    with workspace() as db:
        before={m:db.scalar(select(func.count()).select_from(m)) for m in (Finding,Obligation,Clause)}
    process_document(b['document_id'])
    with workspace() as db:
        assert before=={m:db.scalar(select(func.count()).select_from(m)) for m in before}
        assert db.get(Document,b['document_id']).version==2
    r=client.post('/api/v1/comparisons/version',headers=token(client),json={'left_id':a['document_id'],'right_id':b['document_id']})
    assert r.status_code==200,r.text
    assert any(row['numbers_changed'] and row['status']=='Modified' for row in r.json()['results'])


def test_tenant_isolation_across_every_document_surface(client,workspace,monkeypatch):
    register(client);item=ingest(client,workspace,monkeypatch)
    other=TestClient(app);register(other,'other@example.test')
    cid,did=item['contract_id'],item['document_id']
    for path in [f'/api/v1/contracts/{cid}',f'/api/v1/contracts/{cid}/risks',f'/api/v1/documents/{did}',f'/api/v1/documents/{did}/download',f'/api/v1/documents/{did}/pages',f'/api/v1/reports/contract/{cid}']:
        assert other.get(path).status_code==404,path
    assert other.get('/api/v1/contracts').json()['total']==0
    r=other.post('/api/v1/chat/query',headers=token(other),json={'question':'unlimited liability','contract_ids':[cid]})
    assert r.status_code==404
    r=other.post('/api/v1/chat/query',headers=token(other),json={'question':'unlimited liability'})
    assert r.json()['citations']==[]


def test_csrf_and_session_invalidation(client,workspace):
    register(client)
    assert client.post('/api/v1/auth/logout').status_code==403
    old_cookie=client.cookies.get('contractlens_session')
    assert client.post('/api/v1/auth/logout',headers=token(client)).status_code==200
    replay=TestClient(app);replay.cookies.set('contractlens_session',old_cookie)
    assert replay.get('/api/v1/auth/me').status_code==401


def test_read_only_role_cannot_mutate(client,workspace,monkeypatch):
    register(client);item=ingest(client,workspace,monkeypatch)
    with workspace() as db:
        user=db.scalar(select(User));user.role='Read-only Auditor';db.commit()
    assert client.delete('/api/v1/contracts/'+item['contract_id'],headers=token(client)).status_code==403
    assert client.post('/api/v1/contracts/'+item['contract_id']+'/analyze',headers=token(client)).status_code==403


def test_reviewer_role_required(client,workspace,monkeypatch):
    register(client);item=ingest(client,workspace,monkeypatch)
    with workspace() as db:
        user=db.scalar(select(User));user.role='Contract Manager';db.commit();f=db.scalar(select(Finding))
    assert client.post('/api/v1/reviews/'+f.id+'/decision',headers=token(client),json={'status':'Accepted'}).status_code==403


def test_all_pages_render_with_empty_real_workspace(client,workspace):
    register(client)
    for page in ['dashboard','analytics','contracts','upload','clauses','risks','reviews','obligations','compare','assistant','reports','demo','settings','audit']:
        response=client.get('/'+page)
        assert response.status_code==200,(page,response.text[:100])
        assert 'ContractLens' in response.text


def test_question_evidence_and_absence(client,workspace,monkeypatch):
    register(client);item=ingest(client,workspace,monkeypatch)
    r=client.post('/api/v1/chat/query',headers=token(client),json={'question':'What are the payment terms?','contract_ids':[item['contract_id']]})
    assert r.status_code==200 and r.json()['citations']
    assert 'payable' in r.json()['citations'][0]['text'].lower()
    r=client.post('/api/v1/chat/query',headers=token(client),json={'question':'Which provisions describe moonbase architecture?'})
    assert r.json()['citations']==[]
    assert 'could not be verified' in r.json()['answer']


def test_upload_path_traversal_cannot_control_storage(client,workspace,monkeypatch):
    register(client);monkeypatch.setattr('app.main.submit_job',lambda *args:True)
    r=client.post('/api/v1/documents/upload',headers=token(client),files={'files':('../../escape.txt',TEXT.encode(),'text/plain')})
    item=r.json()['items'][0]
    with workspace() as db:
        doc=db.get(Document,item['document_id'])
        assert '/' not in doc.storage_key and '\\' not in doc.storage_key
        assert doc.filename=='escape.txt'


def test_sql_and_html_injection_treated_as_text(client,workspace,monkeypatch):
    register(client);item=ingest(client,workspace,monkeypatch,TEXT+'\n\n8. Notes\n<script>alert(1)</script>')
    assert client.get('/api/v1/contracts',params={'q':"' OR 1=1 --"}).json()['total']==0
    html=client.get('/contracts/'+item['contract_id']).text
    assert '<script>alert(1)</script>' not in html
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html


def test_report_formula_injection_neutralized():
    data,_=export_rows('test',[{'Value':'=HYPERLINK("https://evil")'}],'csv')
    assert "'=HYPERLINK" in data.decode('utf-8-sig')


def test_audit_immutable_via_orm(client,workspace):
    import pytest
    register(client)
    with workspace() as db:
        event=db.scalar(select(Audit));event.action='tampered'
        with pytest.raises(ValueError,match='immutable'):
            db.commit()


def test_archive_removes_contract_from_retrieval(client,workspace,monkeypatch):
    register(client);item=ingest(client,workspace,monkeypatch)
    assert client.delete('/api/v1/contracts/'+item['contract_id'],headers=token(client)).status_code==200
    assert client.get('/api/v1/contracts').json()['total']==0
    r=client.post('/api/v1/chat/query',headers=token(client),json={'question':'liability'})
    assert r.json()['citations']==[]


def test_approval_gate_and_classification_override(client,workspace,monkeypatch):
    register(client);item=ingest(client,workspace,monkeypatch)
    path='/api/v1/contracts/'+item['contract_id']
    assert client.patch(path,headers=token(client),json={'status':'Approved'}).status_code==409
    risks=client.get(path+'/risks').json()['items']
    for f in risks:
        assert client.post('/api/v1/reviews/'+f['id']+'/decision',headers=token(client),json={'status':'Accepted'}).status_code==200
    assert client.patch(path,headers=token(client),json={'status':'Approved','kind':'Custom Services Agreement'}).status_code==200
    process_document(item['document_id'])
    assert client.get(path).json()['kind']=='Custom Services Agreement'


def test_member_creation_and_role_access(client,workspace):
    register(client)
    response=client.post('/api/v1/settings/members',headers=token(client),json={'name':'Audit Member','email':'auditor@example.test','password':'A-long-auditor-password!','role':'Read-only Auditor'})
    assert response.status_code==200
    assert 'password_hash' not in response.json()
    auditor=TestClient(app)
    assert auditor.post('/api/v1/auth/login',headers=token(auditor),json={'email':'auditor@example.test','password':'A-long-auditor-password!'}).status_code==200
    assert auditor.get('/api/v1/contracts').status_code==200
    assert auditor.post('/api/v1/settings/policy',headers=token(auditor),json={'name':'No permission','jurisdiction':'All','required_categories':[]}).status_code==403


def test_invalid_date_filter_is_validation_error(client,workspace):
    register(client)
    assert client.get('/dashboard?since=not-a-date').status_code==422


def test_renewal_deadline_only_from_known_trigger(client,workspace,monkeypatch):
    register(client)
    text=TEXT+'\n\n6. Term\nExpiration date: 2027-04-01\n\n7. Renewal\nThis agreement renews automatically for 12 months unless either party gives written notice at least 90 days before expiration.'
    item=ingest(client,workspace,monkeypatch,text)
    obs=client.get('/api/v1/contracts/'+item['contract_id']+'/obligations').json()['items']
    renewal=next(o for o in obs if o['frequency']=='Renewal')
    from datetime import date,timedelta
    assert renewal['due_date']==(date(2027,4,1)-timedelta(days=90)).isoformat()


def test_pdf_original_page_preview(client,workspace,monkeypatch):
    register(client);monkeypatch.setattr('app.main.submit_job',lambda *args:True)
    r=client.post('/api/v1/documents/upload',headers=token(client),files={'files':('agreement.pdf',render_sample(TEXT,'pdf'),'application/pdf')})
    item=r.json()['items'][0];process_document(item['document_id'])
    image=client.get('/api/v1/documents/'+item['document_id']+'/preview/1')
    assert image.status_code==200 and image.content.startswith(b'\x89PNG')
    assert client.get('/api/v1/documents/'+item['document_id']+'/preview/999').status_code==404


def test_database_auth_signup_login_and_rejections(client, workspace):
    register(client, 'Login.User@example.test')
    with workspace() as db:
        user = db.scalar(select(User).where(User.email == 'login.user@example.test'))
        assert user.password_hash.startswith('$argon2')
        assert user.password_hash != 'Test-only-password-2026!'
    profile = client.get('/api/v1/auth/me').json()
    assert 'password_hash' not in profile and 'password' not in profile
    duplicate = client.post('/api/v1/auth/register', headers=token(client), json={
        'email': 'LOGIN.USER@example.test', 'password': 'Test-only-password-2026!',
        'name': 'Duplicate', 'organization': 'Duplicate Organization',
    })
    assert duplicate.status_code == 409
    client.post('/api/v1/auth/logout', headers=token(client))
    for email, password in [('login.user@example.test', 'incorrect'), ('unknown@example.test', 'incorrect')]:
        response = client.post('/api/v1/auth/login', headers=token(client), json={'email': email, 'password': password})
        assert response.status_code == 401
        assert response.json()['detail'] == 'Email or password is incorrect.'
    assert client.post('/api/v1/auth/login', headers=token(client), json={
        'email': ' LOGIN.USER@example.test ', 'password': 'Test-only-password-2026!',
    }).status_code == 200
    assert client.get('/api/v1/auth/me').json()['email'] == 'login.user@example.test'
