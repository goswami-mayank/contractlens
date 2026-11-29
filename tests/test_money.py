"""Synthetic regression cases for real-world contract cover sheets and pricing schedules."""
from io import BytesIO
import pytest
import pymupdf
from reportlab.pdfgen import canvas
from PIL import Image, ImageDraw
from app.money import extract_contract_money
from app.processing import extract_metadata, extract_pages, render_ocr_page
from app.services import process_document
from conftest import register, token


def pages(*texts):
    return [{'number': i + 1, 'text': text, 'method': 'native'} for i, text in enumerate(texts)]


def small_font_pdf():
    out = BytesIO()
    c = canvas.Canvas(out, pagesize=(612, 792))
    c.setFont('Helvetica-Bold', 14)
    c.drawString(45, 745, 'STATE OF COLORADO CONTRACT')
    c.setFont('Helvetica', 6)
    for i, row in enumerate([
        ('Contract Maximum Amount', 'Initial Contract Expiration Date'),
        ('Initial Term', 'June 30, 2027'),
        ('State Fiscal Year 2027', '$12,345,678.90'),
        ('Extension Terms', ''),
        ('State Fiscal Year 2028', '$1,234,567.89'),
        ('Total for All State Fiscal Years', '$13,580,246.79'),
    ]):
        c.drawString(45, 690 - i * 11, row[0])
        c.drawRightString(340, 690 - i * 11, row[1])
    c.showPage()
    c.setFont('Helvetica', 10)
    c.drawString(45, 745, 'EXHIBIT F, SAMPLE OPTION LETTER')
    c.drawString(45, 700, 'Insert Contractor Name. State Fiscal Year 20xx')
    c.drawString(45, 675, 'Total for All State Fiscal Years                 $0.00')
    c.showPage()
    c.drawString(45, 745, 'Insurance limits: USD 99,000,000 per occurrence.')
    c.save()
    return out.getvalue()


def test_small_font_table_maximum_and_sample_template(monkeypatch):
    def no_ocr(_):
        raise AssertionError('Readable small native text must not incur OCR calls')
    monkeypatch.setattr('app.ocr.transcribe_page', no_ocr)
    extracted = extract_pages('small-font.pdf', small_font_pdf())
    money = extract_metadata(extracted)['value']
    assert money['status'] == 'EXTRACTED'
    assert money['amount'] == '13580246.79'
    assert money['currency'] == 'USD'
    assert money['currency_status'] == 'INFERRED_FROM_PAGE_CONTEXT'
    assert money['page'] == 1
    assert money['basis'] == 'maximum_all_terms'
    assert money['evidence'] in extracted[0]['text']
    assert 'not guaranteed spend' in money['qualification']
    assert any(c['amount'] == '0.00' and c.get('excluded_reason') for c in money['candidates'])


@pytest.mark.parametrize('text,currency,amount', [
    ('Contract value: USD 123,456.78', 'USD', '123456.78'),
    ('Contract price: EUR 123.456,78', 'EUR', '123456.78'),
    ('Total fees: GBP 12 345,67', 'GBP', '12345.67'),
    ('Contract value: INR 1,23,45,678.90', 'INR', '12345678.90'),
    ('Contract value: INR1,25,000', 'INR', '125000.00'),
    ('Total contract value: 123,456.78 USD', 'USD', '123456.78'),
    ('Total consideration: \u00a3 12,345.67', 'GBP', '12345.67'),
    ('Grand total: \u20ac 12.345,67', 'EUR', '12345.67'),
    ('Contract amount: \u20b9 1,25,000', 'INR', '125000.00'),
    ('Contract value: US$12,345.67', 'USD', '12345.67'),
    ('Total fees: C$12,345.67', 'CAD', '12345.67'),
    ('Total contract value: USD 1.25 million', 'USD', '1250000.00'),
    ('Total contract value: INR 2.5 crore', 'INR', '25000000.00'),
    ('Contract value:\n\nUSD\n45,678.91', 'USD', '45678.91'),
    ('Contract value: USD 0.00', 'USD', '0.00'),
])
def test_currency_and_number_formats(text, currency, amount):
    money = extract_contract_money(pages(text))
    assert money['status'] == 'EXTRACTED'
    assert money['currency'] == currency
    assert money['amount'] == amount
    assert money['evidence'] in text


def test_ambiguous_dollar_is_not_assumed_usd():
    money = extract_contract_money(pages('Contract value: $25,000.25'))
    assert money['status'] == 'NEEDS_REVIEW'
    assert money['amount'] == '25000.25'
    assert money['currency'] is None


def test_conflicting_explicit_totals_need_review():
    money = extract_contract_money(pages('Contract value: USD 12,000', 'Contract value: USD 14,000'))
    assert money['status'] == 'NEEDS_REVIEW'
    assert money['amount'] is None
    assert {c['page'] for c in money['candidates']} == {1, 2}


def test_later_page_and_repeated_totals():
    extracted = pages('Agreement cover: no monetary terms.', 'Total consideration: EUR 25,500.50', 'Total consideration: EUR 25,500.50')
    money = extract_contract_money(extracted)
    assert money['status'] == 'EXTRACTED'
    assert money['page'] == 2
    assert money['amount'] == '25500.50'


def test_rates_insurance_limits_and_component_sums_are_not_contract_value():
    money = extract_contract_money(pages('Insurance coverage: USD 9,000,000.\nMonthly fees: USD 5,000\nContract value: USD 2,000 per user\nYear 2027: USD 30,000\nYear 2028: USD 40,000'))
    assert money['status'] == 'NOT_FOUND'
    assert money['amount'] is None


def test_different_table_column_cannot_supply_the_value():
    money = extract_contract_money(pages('Contract Maximum Amount       Insurance Limit\nFiscal Year 2027              USD 9,000,000\nFiscal Year 2028              USD 2,000,000'))
    assert money['status'] == 'NOT_FOUND'


def test_example_reference_on_cover_does_not_exclude_actual_total():
    money = extract_contract_money(pages('STATE OF COLORADO CONTRACT\nTotal for All State Fiscal Years $42,000\nExhibits\n6. Exhibit F, Sample Option Letter'))
    assert money['status'] == 'EXTRACTED'
    assert money['amount'] == '42000.00'


def test_invoice_grand_total_does_not_override_explicit_contract_value():
    money = extract_contract_money(pages('Contract value: USD 20,000', 'Invoice example\nGrand total: USD 999,999'))
    assert money['amount'] == '20000.00'
    assert money['page'] == 1


def test_separate_unlabelled_number_is_not_concatenated():
    money = extract_contract_money(pages('Contract value: USD 1200             2027'))
    assert money['amount'] is None


def test_mixed_native_and_raster_page_triggers_gpt_ocr(monkeypatch):
    image = Image.new('RGB', (1200, 600), 'white')
    ImageDraw.Draw(image).text((30, 30), 'Total contract value: USD 12,345.67', fill='black')
    png = BytesIO(); image.save(png, format='PNG')
    doc = pymupdf.open(); page = doc.new_page()
    page.insert_text((35, 40), 'Agreement number 2027. Contract maximum amount in pricing table below.')
    page.insert_image(pymupdf.Rect(30, 100, 560, 450), stream=png.getvalue())
    calls = []
    monkeypatch.setattr('app.ocr.transcribe_page', lambda data: calls.append(data) or 'Agreement number 2027.\nTotal contract value: USD 12,345.67')
    result = extract_pages('mixed.pdf', doc.tobytes())
    assert len(calls) == 1
    assert result[0]['method'] == 'gpt-ocr'
    assert extract_metadata(result)['value']['amount'] == '12345.67'


def test_ocr_render_resolves_small_text_with_bounded_image():
    doc = pymupdf.open(); page = doc.new_page(width=612, height=792)
    page.insert_text((30, 30), 'Contract value: USD 1,234.56', fontsize=5)
    with Image.open(BytesIO(render_ocr_page(page))) as image:
        assert max(image.size) <= 3200
        assert min(image.size) > 2000


def test_small_font_pdf_end_to_end_and_reanalysis(client, workspace, monkeypatch):
    register(client)
    monkeypatch.setattr('app.main.submit_job', lambda *args: True)
    r = client.post('/api/v1/documents/upload', headers=token(client), files={'files': ('small-font.pdf', small_font_pdf(), 'application/pdf')})
    item = r.json()['items'][0]
    process_document(item['document_id'])
    response = client.get('/api/v1/contracts/' + item['contract_id'])
    assert response.status_code == 200
    money = response.json()['metadata_fields']['value']
    assert money['amount'] == '13580246.79'
    assert response.json()['currency'] == 'USD'
    html = client.get('/contracts/' + item['contract_id']).text
    assert '13,580,246.79' in html
    assert 'Maximum incl. extensions' in html
    assert 'Source p. 1' in html
    # Re-analysis must refresh metadata from saved pages, not require a duplicate upload.
    from app.database import Contract
    with workspace() as db:
        c = db.get(Contract, item['contract_id']); c.value = None; c.currency = None; db.commit()
    process_document(item['document_id'])
    assert client.get('/api/v1/contracts/' + item['contract_id']).json()['metadata_fields']['value']['amount'] == money['amount']
