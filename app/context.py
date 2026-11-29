"""Local, topic-diverse evidence selection with explicit model input bounds."""
import json
import re

TOPICS = {
    'financial': r'payment|invoic|fees|pricing|financial|\b(?:USD|EUR|GBP|INR)\b|[$\u00a3\u20ac\u20b9]\s*\d',
    'liability': r'liabilit|indemnif|insurance|warrant',
    'termination': r'terminat|renewal|renew automatically|notice period',
    'data': r'personal data|data protection|data processing|security breach|retention|delet',
    'ownership': r'intellectual property|ownership|work product|licen[cs]',
    'operational': r'service level|uptime|disaster recovery|force majeure|subcontract',
    'governance': r'governing law|jurisdiction|precedence|amendment|confidential|audit',
}
FOCUS = re.compile('|'.join(TOPICS.values()), re.I)


def source_excerpt(text, focus=FOCUS, limit=1600):
    if len(text) <= limit:
        return text
    match = focus.search(text)
    center = match.start() if match else 0
    start = max(0, center - 200)
    return text[start:start + limit]


def review_packets(clauses, max_total_chars=24000):
    """Read every clause locally, then round-robin topics plus referenced neighbouring clauses."""
    queues = {topic: [] for topic in TOPICS}
    by_number = {c.get('number'): c for c in clauses if c.get('number')}
    for c in clauses:
        text = c['category'] + '\n' + c['text']
        for topic, pattern in TOPICS.items():
            match = re.search(pattern, text, re.I)
            if match:
                # Prefer exact category match and potential risk language, never document position alone.
                score = 3 * bool(re.search(pattern, c['category'], re.I)) + len(re.findall(r'unlimited|uncapped|conflict|without|sole discretion|shall|must', text, re.I))
                queues[topic].append((score, c))
    for topic in queues:
        queues[topic].sort(key=lambda pair: -pair[0])
    ranked = []
    seen = set()
    for rank in range(max((len(items) for items in queues.values()), default=0)):
        for items in queues.values():
            if rank < len(items):
                c = items[rank][1]
                if c['id'] not in seen:
                    seen.add(c['id']); ranked.append(c)
                    for number in re.findall(r'(?:section|clause)\s+(\d+(?:\.\d+)*)', c['text'], re.I)[:2]:
                        reference = by_number.get(number)
                        if reference and reference['id'] not in seen:
                            seen.add(reference['id']); ranked.append(reference)
    ranked.extend(c for c in clauses if c['id'] not in seen)
    packets = []
    remaining = max_total_chars
    cursor = 0
    while remaining >= 2000 and cursor < len(ranked) and len(packets) < 2:
        budget = min(12000, remaining)
        packet = []
        while cursor < len(ranked):
            c = ranked[cursor]
            item = {'clause_id': c['id'], 'page': c['page'], 'category': c['category'], 'text': source_excerpt(c['text'])}
            if len(json.dumps(packet + [item])) > budget:
                break
            packet.append(item); cursor += 1
        if not packet:
            break
        packets.append(packet)
        remaining -= len(json.dumps(packet))
    return packets


def qa_sources(question, sources, max_chars=12000):
    words = re.findall(r'[a-z]{4,}', question.lower())
    focus = re.compile('|'.join(re.escape(word) for word in words), re.I) if words else FOCUS
    selected = []
    for source in sources:
        entry = {key: source[key] for key in ('clause_id', 'page', 'contract_title', 'text')}
        entry['text'] = source_excerpt(entry['text'], focus, limit=1600)
        if len(json.dumps(selected + [entry])) > max_chars:
            break
        selected.append(entry)
    return selected
