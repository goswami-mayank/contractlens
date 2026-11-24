"""Re-run deterministic analysis for demo documents without deleting reviewer decisions."""
from sqlalchemy import select
from app.database import SessionLocal,Contract,Document
from app.services import process_document

with SessionLocal() as db:
    docs=list(db.scalars(select(Document.id).join(Contract).where(Contract.simulated==True)))
for document_id in docs:
    process_document(document_id)
print(f'Refreshed {len(docs)} simulated document analyses. Original findings and human decisions preserved.')
