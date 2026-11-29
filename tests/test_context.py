import json
from app.context import review_packets, qa_sources


def clause(i, category, text):
    return {'id':str(i), 'number':str(i), 'page':i+1, 'category':category, 'text':text}


def test_review_samples_whole_document_and_bounds_total_context():
    clauses = [clause(i, 'Other', 'General description. '*1000) for i in range(200)]
    clauses += [clause(201, 'Limitation of Liability', 'Supplier has unlimited liability. See clause 202.'),clause(202,'Termination','Either party may terminate on 30 days notice.')]
    packets = review_packets(clauses)
    assert len(packets) <= 2
    assert sum(len(json.dumps(packet)) for packet in packets) <= 24000
    entries = [item for packet in packets for item in packet]
    assert {'201', '202'} <= {item['clause_id'] for item in entries}
    for entry in entries:
        source = next(c for c in clauses if c['id'] == entry['clause_id'])
        assert entry['text'] in source['text']


def test_qa_uses_relevant_contiguous_evidence_instead_of_large_clauses():
    text = 'General drafting. '*6000 + ' Payment is due within 45 days. ' + 'Other content. '*1000
    sources = [{'clause_id':str(i), 'page':i+1, 'contract_title':'Synthetic agreement', 'text':text} for i in range(6)]
    packet = qa_sources('What is the payment deadline?', sources)
    assert len(json.dumps(packet)) <= 12000
    assert all('Payment is due within 45 days.' in item['text'] for item in packet)
    assert all(item['text'] in text for item in packet)
