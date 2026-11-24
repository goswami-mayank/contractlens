"""Tenant-scoped retrieval abstraction: lexical baseline plus optional embedding fusion."""
from math import sqrt
from sqlalchemy import select
from app.database import Embedding, Clause, Contract
from app.config import settings


def index_embeddings(db, clauses):
    if not settings.openai_embedding_model or not settings.openai_api_key:
        return
    from openai import OpenAI
    client=OpenAI(api_key=settings.openai_api_key,timeout=40,max_retries=2)
    for start in range(0,len(clauses),32):
        batch=[c for c in clauses[start:start+32] if not db.scalar(select(Embedding.id).where(Embedding.clause_id==c['id']))]
        if not batch:
            continue
        result=client.embeddings.create(model=settings.openai_embedding_model,input=[c['text'][:16000] for c in batch])
        for c,item in zip(batch,sorted(result.data,key=lambda item:item.index)):
            db.add(Embedding(clause_id=c['id'],model=settings.openai_embedding_model,vector=item.embedding))
        db.commit()


def hybrid_retrieve(db, org_id, question, contract_ids=None, limit=6):
    from app.services import lexical_retrieve, latest_ids, evidence_dict
    lexical=lexical_retrieve(db,org_id,question,contract_ids,limit*2)
    if not settings.vector_search_enabled or not settings.openai_embedding_model:
        return lexical[:limit]
    try:
        from openai import OpenAI
        query=OpenAI(api_key=settings.openai_api_key,timeout=30,max_retries=1).embeddings.create(model=settings.openai_embedding_model,input=question).data[0].embedding
        stmt=select(Embedding,Clause,Contract.title).join(Clause,Embedding.clause_id==Clause.id).join(Contract).where(Contract.org_id==org_id,Contract.archived==False,Clause.document_id.in_(latest_ids(db,org_id)),Embedding.model==settings.openai_embedding_model)
        if contract_ids:
            stmt=stmt.where(Contract.id.in_(contract_ids))
        ranked=[]
        for embedding,clause,title in db.execute(stmt.limit(5000)):
            if len(query)!=len(embedding.vector):
                continue
            norm=sqrt(sum(x*x for x in query))*sqrt(sum(x*x for x in embedding.vector))
            similarity=sum(x*y for x,y in zip(query,embedding.vector))/norm if norm else 0
            if similarity>=.3:
                ranked.append((similarity,{**evidence_dict(clause),'contract_id':clause.contract_id,'contract_title':title,'category':clause.category}))
        semantic=[item for _,item in sorted(ranked,key=lambda pair:pair[0],reverse=True)[:limit*2]]
        scores={};items={}
        for ranking in (lexical,semantic):
            for rank,item in enumerate(ranking):
                key=item['clause_id'];items[key]=item;scores[key]=scores.get(key,0)+1/(60+rank+1)
        return [items[key] for key in sorted(scores,key=scores.get,reverse=True)[:limit]]
    except Exception:
        return lexical[:limit]
