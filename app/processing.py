"""Bounded document extraction. No external links, macros or embedded code are executed."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile, BadZipFile
import re
from app.config import settings

MIMES = {'.pdf': 'application/pdf', '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', '.txt': 'text/plain', '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}


class DocumentError(ValueError):
    pass


def page_needs_ocr(page, text):
    """Catch sparse, corrupt and partly rasterized pages, not just wholly scanned PDFs."""
    if len(text.strip()) < 30:
        return True
    if text.count('\ufffd') >= 3 and text.count('\ufffd') / max(1, len(text)) > .02:
        return True
    import pymupdf
    area = page.rect.get_area()
    if not area:
        return False
    image_area = sum((page.rect & pymupdf.Rect(item['bbox'])).get_area() for item in page.get_image_info())
    coverage = min(1, image_area / area)
    if coverage >= .35 and len(text.strip()) < 1000:
        return True
    money_heading = re.search(r'contract\s+(?:value|maximum|amount)|total\s+fees|pricing\s+schedule', text, re.I)
    money_token = re.search(r'(?:USD|EUR|GBP|INR|[$\u00a3\u20ac\u20b9])\s*\d', text, re.I)
    return bool(coverage >= .12 and money_heading and not money_token)


def render_ocr_page(page):
    import pymupdf
    # Up to 300 dpi improves small print; cap the longest image edge to bound payloads.
    scale = min(300 / 72, 3200 / max(page.rect.width, page.rect.height))
    return page.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).tobytes('png')


def validate_file(filename: str, content: bytes):
    ext = Path(filename).suffix.lower()
    if ext not in MIMES:
        raise DocumentError('Unsupported format. Use PDF, DOCX, TXT or XLSX. Legacy DOC requires conversion to DOCX.')
    if not content:
        raise DocumentError('The file is empty.')
    if len(content) > settings.max_upload_size_mb * 1024 * 1024:
        raise DocumentError(f'File exceeds the {settings.max_upload_size_mb} MB limit.')
    if ext == '.pdf' and not content.startswith(b'%PDF-'):
        raise DocumentError('File content does not match PDF format.')
    if ext in ('.docx', '.xlsx'):
        try:
            with ZipFile(BytesIO(content)) as archive:
                items = archive.infolist()
                if sum(x.file_size for x in items) > 150 * 1024 * 1024 or len(items) > 10000:
                    raise DocumentError('Document expands beyond the safe processing limit.')
                required = 'word/document.xml' if ext == '.docx' else 'xl/workbook.xml'
                if required not in archive.namelist():
                    raise DocumentError('File content does not match its extension.')
                if any('vbaproject' in x.filename.lower() for x in items):
                    raise DocumentError('Macro-enabled documents are not accepted.')
        except BadZipFile:
            raise DocumentError('The Office document is corrupted.')
    if ext == '.txt':
        try:
            decoded = content.decode('utf-8-sig')
            if '\x00' in decoded:
                raise ValueError()
        except (UnicodeDecodeError, ValueError):
            raise DocumentError('Text must be UTF-8 and contain no binary data.')
    return ext, MIMES[ext]


def extract_pages(filename: str, content: bytes):
    ext, _ = validate_file(filename, content)
    pages = []
    try:
        if ext == '.pdf':
            import pymupdf as fitz
            with fitz.open(stream=content, filetype='pdf') as doc:
                if doc.needs_pass:
                    raise DocumentError('Encrypted PDF: remove password protection before upload.')
                if len(doc) > settings.max_document_pages:
                    raise DocumentError('Document exceeds the configured page limit.')
                for page in doc:
                    text, method = page.get_text(sort=True), 'native'
                    if page_needs_ocr(page, text):
                        if not settings.ocr_enabled:
                            raise DocumentError('Scanned PDF requires OCR; OCR is disabled.')
                        try:
                            from app.ocr import transcribe_page
                            text = transcribe_page(render_ocr_page(page))
                            method = 'gpt-ocr'
                        except Exception:
                            raise DocumentError('OpenAI OCR unavailable or failed. Verify API credentials and OCR model access, then retry. No text has been invented.')
                    pages.append({'number': len(pages) + 1, 'text': text, 'method': method})
        elif ext == '.docx':
            from docx import Document
            doc = Document(BytesIO(content))
            # DOCX has no reliable physical pagination without a rendering engine.
            # Segments are explicitly labelled logical pages in the UI.
            texts = [p.text for p in doc.paragraphs]
            texts += [' | '.join(c.text for c in row.cells) for t in doc.tables for row in t.rows]
            pages = logical_pages('\n\n'.join(texts), 'logical')
        elif ext == '.xlsx':
            from openpyxl import load_workbook
            book = load_workbook(BytesIO(content), read_only=True, data_only=True, keep_links=False)
            for sheet in book:
                lines = []
                for i, row in enumerate(sheet.iter_rows(values_only=True)):
                    if i > 20000:
                        raise DocumentError('Spreadsheet exceeds the row processing limit.')
                    lines.append(' | '.join('' if x is None else str(x) for x in row))
                pages.append({'number': len(pages) + 1, 'text': sheet.title + '\n' + '\n'.join(lines), 'method': 'worksheet'})
            book.close()
        else:
            pages = logical_pages(content.decode('utf-8-sig'), 'logical')
    except DocumentError:
        raise
    except Exception:
        raise DocumentError('The document could not be read. It may be corrupted or unsupported.')
    if len(pages) > settings.max_document_pages:
        raise DocumentError('Document exceeds the configured page limit.')
    if not any(p['text'].strip() for p in pages):
        raise DocumentError('No readable text was found in the document.')
    return pages


def logical_pages(text, method):
    return [{'number': i + 1, 'text': chunk, 'method': method} for i, chunk in enumerate(text.split('\f'))]


TAXONOMY = {
    'Definitions': r'definitions|defined terms', 'Scope of Work': r'scope of (?:work|services)',
    'Deliverables': r'deliverables|acceptance criteria', 'Pricing and Fees': r'pricing|price increases|fees',
    'Payment Terms': r'payment|invoices? payable', 'Taxes': r'taxes|duties', 'Late Payment': r'late payment|late fees',
    'Term': r'^(?:\d+[.\s]+)?term\b|effective date|expiration date', 'Renewal': r'renewal|renews? automatically',
    'Termination for Convenience': r'termination for convenience', 'Termination for Cause': r'termination|terminate',
    'Termination for Insolvency': r'insolvency|bankruptcy', 'Confidentiality': r'confidential', 'Non-Disclosure': r'non.disclosure',
    'Intellectual Property Ownership': r'intellectual property|ownership|work product', 'Intellectual Property Licensing': r'ip licens',
    'Data Protection': r'data protection|personal data', 'Data Processing': r'data processing',
    'Information Security': r'information security|security breach', 'Audit Rights': r'audit',
    'Indemnification': r'indemnif', 'Limitation of Liability': r'liability|liability cap',
    'Insurance': r'insurance', 'Warranty': r'warrant', 'Disclaimer': r'disclaimer',
    'Service Levels': r'service levels|uptime', 'Service Credits': r'service credits',
    'Force Majeure': r'force majeure', 'Dispute Resolution': r'dispute resolution', 'Arbitration': r'arbitration',
    'Governing Law': r'governing law|governed by', 'Jurisdiction': r'jurisdiction|courts of',
    'Assignment': r'assignment|assign this', 'Subcontracting': r'subcontract', 'Exclusivity': r'exclusiv',
    'Non-Solicitation': r'non.solicit', 'Non-Competition': r'non.compet', 'Change Control': r'change control',
    'Business Continuity': r'business continuity', 'Disaster Recovery': r'disaster recovery',
    'Compliance with Laws': r'compliance with laws', 'Regulatory Obligations': r'regulatory',
    'Record Retention': r'record retention|retain.*indefinitely', 'Publicity': r'publicity', 'Notices': r'notices',
    'Survival': r'survival|survive', 'Severability': r'severability', 'Entire Agreement': r'entire agreement',
    'Amendment': r'amendment', 'Order of Precedence': r'precedence',
}


def classify_clause(text):
    heading = text.split('\n')[0].split('. ', 1)[-1][:150]
    for category, pattern in TAXONOMY.items():
        if re.search(pattern, heading, re.I):
            return category
    for category, pattern in TAXONOMY.items():
        if re.search(pattern, text, re.I):
            return category
    return 'Other'


def segment_clauses(pages):
    text = '\n'.join(p['text'] for p in pages)
    starts, cursor = [], 0
    for page in pages:
        starts.append((cursor, page['number']))
        cursor += len(page['text']) + 1
    boundary = list(re.finditer(r'(?m)^(?:\d{1,3}(?:\.\d+)*[.)]?\s+[A-Z][^\n]{1,180}|[A-Z][A-Za-z /&-]{2,70}:)\s*', text))
    if not boundary:
        boundary = list(re.finditer(r'(?m)^\S[^\n]*', text))
    result = []
    for i, match in enumerate(boundary):
        start = match.start()
        end = boundary[i+1].start() if i + 1 < len(boundary) else len(text)
        raw = text[start:end]
        # Preserve exact source substring; trim only boundary whitespace with offset adjustment.
        lead = len(raw) - len(raw.lstrip())
        start += lead
        raw = raw.strip()
        end = start + len(raw)
        if len(raw) < 12:
            continue
        page = max(n for offset, n in starts if offset <= start)
        end_page = max(n for offset, n in starts if offset < end)
        number = re.match(r'\d+(?:\.\d+)*', raw)
        result.append(dict(category=classify_clause(raw), title=raw.split('\n')[0][:180], number=number.group() if number else str(i+1), text=raw, summary='', page=page, end_page=end_page, start_offset=start, end_offset=end, confidence=.92 if number else .65))
    return result


def extract_metadata(pages):
    text = '\n'.join(p['text'] for p in pages)
    patterns = {
        'effective_date': r'Effective date:\s*(\d{4}-\d{2}-\d{2})',
        'expiry_date': r'(?:Expiration|Expiry) date:\s*(\d{4}-\d{2}-\d{2})',
        'agreement_date': r'Agreement date:\s*(\d{4}-\d{2}-\d{2})',
        'execution_date': r'Execution date:\s*(\d{4}-\d{2}-\d{2})',
        'renewal_date': r'Renewal date:\s*(\d{4}-\d{2}-\d{2})',
        'counterparty': r'(?:Supplier|Second party):\s*([^\n]+)',
        'first_party': r'(?:Customer|First party):\s*([^\n]+)',
        'governing_law': r'(?:governed by (?:the laws of )?|Governing law:\s*)([^.\n]+)',
        'jurisdiction': r'(?:courts of|Jurisdiction:)\s*([^.;\n]+)',
        'payment_terms': r'((?:Invoices? (?:are )?payable|Payment (?:is )?due)[^.\n]+)',
        'signatories': r'Signed by:\s*([^\n]+)',
        'notice_address': r'Notice address:\s*([^\n]+)',
        'confidentiality': r'Classification:\s*([^\n]+)',
        'amendment_reference': r'Amends:\s*([^\n]+)',
    }
    data = {}
    for key, pattern in patterns.items():
        m = re.search(pattern, text, re.I)
        if m:
            offset, page_no = 0, 1
            for p in pages:
                if offset <= m.start():
                    page_no = p['number']
                offset += len(p['text']) + 1
            data[key] = {'value': m.group(1).strip(), 'status': 'EXTRACTED', 'page': page_no, 'evidence': m.group(0), 'method': 'explicit-pattern', 'confidence': .95}
        else:
            data[key] = {'value': None, 'status': 'NOT_FOUND', 'page': None, 'evidence': None, 'reason': 'No supported explicit field pattern was found; verify the source document.'}
    for key in ('contract_identifier','execution_date','contract_category','legal_entities','registered_business_names','amendment_references','related_agreement_references'):
        data.setdefault(key,{'value':None,'status':'NOT_FOUND','page':None,'evidence':None,'reason':'No verified explicit value was identified by the configured extractor.'})
    from app.money import extract_contract_money
    from app.semantic_metadata import refine_money
    data['value'] = refine_money(pages, extract_contract_money(pages))
    kinds = ['Master Service Agreement', 'Non-Disclosure Agreement', 'SaaS Agreement', 'Vendor Agreement', 'Employment Agreement', 'Consulting Agreement', 'Software License Agreement', 'Data Processing Agreement', 'Service Level Agreement', 'Purchase Agreement', 'Amendment']
    data['kind'] = next((k for k in kinds if k.lower() in text[:1500].lower()), 'Unclassified')
    return data
