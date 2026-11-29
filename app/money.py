"""Evidence-preserving monetary extraction; never choose the largest number as contract value."""
from decimal import Decimal, InvalidOperation
import re

ISO = r'USD|EUR|GBP|INR|CAD|AUD|NZD|SGD|HKD|JPY|CHF|AED|SAR|ZAR|CNY'
TOKEN = rf'(?:US\$|CA\$|C\$|AU\$|A\$|NZ\$|S\$|HK\$|\b(?:{ISO})(?![A-Za-z])|[\u00a3\u20ac\u20b9$])'
NUMBER = r'\d(?:[\d.,\u00a0\u202f ]*\d)?'
SCALE = r'(?:thousand|million|billion|crores?|lakhs?)'
MONEY = re.compile(rf'(?P<prefix>{TOKEN})\s*(?P<number>{NUMBER})(?:[ \t]*(?P<scale>{SCALE})\b)?|(?P<suffix_number>{NUMBER})(?:[ \t]*(?P<suffix_scale>{SCALE})\b)?[ \t]*(?P<suffix>\b(?:{ISO})\b)(?!\s*\d)', re.I)
LABELS = [
    (r'total\s+for\s+all\s+(?:state\s+)?fiscal\s+years|total\s+(?:contract\s+)?(?:value|amount)\s+(?:including|inclusive\s+of)\s+(?:all\s+)?(?:options|extensions)', 'maximum_all_terms', 120),
    (r'(?:total|aggregate|overall)\s+(?:contract|agreement)\s+(?:value|amount|price|consideration)|total\s+consideration', 'contract_total', 110),
    (r'contract\s+maximum\s+amount|maximum\s+(?:contract|agreement)\s+(?:amount|value|price)|(?:contract|agreement)\s+(?:value|amount|price)', 'contract_total', 100),
    (r'(?:contract|agreement)[^\n.;]{0,45}(?:not\s+to\s+exceed|shall\s+not\s+exceed)|not[- ]to[- ]exceed\s+(?:contract\s+)?(?:amount|price)', 'maximum_contract_amount', 100),
    (r'total\s+fees', 'contract_total', 95),
    (r'grand\s+total', 'contract_total', 85),
    (r'initial\s+term\s+(?:amount|value|fees|price)', 'initial_term', 65),
    (r'annual\s+(?:fees?|price|subscription)|monthly\s+(?:fees?|price|subscription)|(?:fees?|price)\s+per\s+(?:month|year)', 'recurring_fee', 30),
]
LABEL_PATTERNS = [(re.compile(pattern, re.I), basis, priority) for pattern, basis, priority in LABELS]
STATES = ('Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming')


def is_template_page(text):
    return bool(re.search(r'(?im)^[ \t]*(?:EXHIBIT\s+[A-Z0-9]+[, :\t-]+)?(?:SAMPLE|SPECIMEN|TEMPLATE|ILLUSTRATIVE)\s+(?:OPTION\s+LETTER|FORM|CONTRACT|AGREEMENT|SCHEDULE)\b', text))


def decimal_amount(number, scale=None):
    """Support Western, Indian and decimal-comma formats without binary float arithmetic."""
    space_groups = number.split()
    if len(space_groups) > 1 and any(not re.fullmatch(r'\d{3}(?:[.,]\d{1,2})?', group) for group in space_groups[1:]):
        raise ValueError('Ambiguous spaced monetary columns')
    number = re.sub(r'[\s\u00a0\u202f]', '', number)
    if ',' in number and '.' in number:
        decimal_mark = ',' if number.rfind(',') > number.rfind('.') else '.'
        grouping = '.' if decimal_mark == ',' else ','
        number = number.replace(grouping, '').replace(decimal_mark, '.')
    elif ',' in number:
        pieces = number.split(',')
        if len(pieces) == 2 and len(pieces[-1]) in (1, 2):
            number = '.'.join(pieces)
        else:
            number = ''.join(pieces)
    elif number.count('.') > 1:
        if all(len(part) == 3 for part in number.split('.')[1:]):
            number = number.replace('.', '')
        else:
            raise ValueError('Ambiguous monetary separators')
    try:
        value = Decimal(number)
    except InvalidOperation as exc:
        raise ValueError('Invalid amount') from exc
    multipliers = {'thousand': 1000, 'million': 1000000, 'billion': 1000000000, 'lakh': 100000, 'lakhs': 100000, 'crore': 10000000, 'crores': 10000000}
    value *= multipliers.get((scale or '').lower(), 1)
    if value != value.quantize(Decimal('.01')):
        raise ValueError('Ambiguous sub-cent total')
    if value < 0 or value > Decimal('99999999999999999999'):
        raise ValueError('Amount outside supported range')
    return format(value.quantize(Decimal('.01')), 'f')


def currency_for(token, page_text):
    upper = token.upper()
    symbols = {'\u00a3': 'GBP', '\u20ac': 'EUR', '\u20b9': 'INR', 'US$': 'USD', 'CA$': 'CAD', 'C$': 'CAD', 'AU$': 'AUD', 'A$': 'AUD', 'NZ$': 'NZD', 'S$': 'SGD', 'HK$': 'HKD'}
    if upper in symbols:
        return symbols[upper], 'EXPLICIT', token
    if upper != '$':
        return upper, 'EXPLICIT', token
    contexts = [
        ('USD', rf'\bUSD\b|U\.?S\.?\s+dollars?\b|United States\s+dollars?\b|STATE\s+OF\s+(?:{STATES})\s+CONTRACT\b'),
        ('CAD', r'\bCAD\b|Canadian\s+dollars?\b'),
        ('AUD', r'\bAUD\b|Australian\s+dollars?\b'),
        ('NZD', r'\bNZD\b|New Zealand\s+dollars?\b'),
        ('SGD', r'\bSGD\b|Singapore\s+dollars?\b'),
        ('HKD', r'\bHKD\b|Hong Kong\s+dollars?\b'),
    ]
    found = [(code, re.search(pattern, page_text, re.I)) for code, pattern in contexts]
    found = [(code, match.group()) for code, match in found if match]
    if len(found) == 1:
        return found[0][0], 'INFERRED_FROM_PAGE_CONTEXT', found[0][1]
    return None, 'AMBIGUOUS', None


def adjacent_label(text, money):
    """Associate labels within a row or a nearby wrapped field, not across unrelated columns."""
    associations = []
    for pattern, basis, priority in LABEL_PATTERNS:
        before_start = max(0, money.start() - 180)
        before = text[before_start:money.start()]
        for label in pattern.finditer(before):
            gap = before[label.end():]
            allowed = r'[\s:|=()\[\].\-\u2013\u2014]*(?:(?:is|of|shall\s+be|equals|up\s+to|exclusive\s+of\s+tax|excluding\s+tax|including\s+tax)\s*[:=]?\s*)?'
            if re.fullmatch(allowed, gap, re.I) and gap.count('\n') <= 3:
                associations.append((priority, basis, before_start + label.start(), money.end(), label.group()))
        # Support value-first cells without associating a different row's amount.
        after = text[money.end():money.end() + 100]
        for label in pattern.finditer(after):
            if re.fullmatch(r'[ \t:|=()\-]*', after[:label.start()]):
                associations.append((priority, basis, money.start(), money.end() + label.end(), label.group()))
    return max(associations, default=None, key=lambda item: item[0])


def extract_contract_money(pages):
    candidates = []
    for page in pages:
        text = page['text']
        template_page = is_template_page(text)
        for match in MONEY.finditer(text):
            association = adjacent_label(text, match)
            if not association:
                continue
            priority, basis, start, end, label = association
            # A total beside a rate, liability limit or sample option is not overall consideration.
            row_start = text.rfind('\n', 0, start) + 1
            row_end = text.find('\n', end)
            row = text[row_start:row_end if row_end >= 0 else len(text)]
            if re.search(r'\b(?:liability|insurance|coverage|deductible|per\s+(?:hour|day|month|year|user|seat))\b', row, re.I):
                priority = min(priority, 30)
                basis = 'other_or_recurring_amount'
            try:
                amount = decimal_amount(match.group('number') or match.group('suffix_number'), match.group('scale') or match.group('suffix_scale'))
            except ValueError:
                continue
            token = match.group('prefix') or match.group('suffix')
            currency, currency_status, currency_evidence = currency_for(token, text)
            evidence = text[start:end]
            if basis == 'contract_total' and re.search(r'maximum', label, re.I):
                basis = 'maximum_contract_amount'
            candidates.append({'value': f'{currency} {Decimal(amount):,.2f}' if currency else match.group(), 'amount': amount, 'currency': currency, 'currency_status': currency_status, 'currency_evidence': currency_evidence, 'page': page['number'], 'evidence': evidence, 'raw_value': match.group(), 'basis': basis, 'priority': priority, 'method': 'contextual-money-v2', 'confidence': .65 if page.get('method', '').startswith('gpt') else .95})
            if template_page:
                candidates[-1]['excluded_reason'] = 'Amount occurs on a page explicitly headed as a sample, specimen or template.'
    usable = [candidate for candidate in candidates if candidate['priority'] >= 65 and not candidate.get('excluded_reason')]
    if not usable:
        return {'value': None, 'amount': None, 'currency': None, 'status': 'NOT_FOUND', 'page': None, 'evidence': None, 'reason': 'No unambiguous labelled contract total or initial-term amount was found. Rates, insurance limits and instalments are not assumed to be contract value.', 'candidates': candidates[:25]}
    priority = max(candidate['priority'] for candidate in usable)
    best = [candidate for candidate in usable if candidate['priority'] == priority]
    distinct = {(candidate['amount'], candidate['currency']) for candidate in best}
    if len(distinct) > 1:
        return {'value': None, 'amount': None, 'currency': None, 'status': 'NEEDS_REVIEW', 'page': None, 'evidence': None, 'reason': 'Multiple equally ranked contract totals conflict. Confirm the applicable agreement, scope and amendments.', 'candidates': best[:25]}
    selected = best[0]
    result = {**selected, 'status': 'EXTRACTED', 'candidates': candidates[:25]}
    if selected['currency'] is None:
        result['status'] = 'NEEDS_REVIEW'
        result['reason'] = 'The numeric amount is explicit, but the dollar currency could not be established from its page.'
    if selected['basis'] == 'maximum_all_terms':
        result['qualification'] = 'Stated maximum across all fiscal years, including extension terms where shown; not guaranteed spend or initial-term value.'
    elif selected['basis'] == 'maximum_contract_amount':
        result['qualification'] = 'Contractual maximum or ceiling; not guaranteed spend.'
    elif selected['basis'] == 'initial_term':
        result['qualification'] = 'Initial-term amount only. No aggregate across extensions was established.'
    return result
