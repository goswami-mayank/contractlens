from io import BytesIO, StringIO
import csv
from xml.sax.saxutils import escape


def export_rows(title, rows, fmt):
    headers = list(rows[0]) if rows else ['Message']
    if not rows:
        rows = [{'Message': 'No records match this report.'}]
    if fmt == 'csv':
        out = StringIO(newline='')
        writer = csv.DictWriter(out, fieldnames=headers)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: safe_cell(str(value or '')) for key, value in row.items()})
        return out.getvalue().encode('utf-8-sig'), 'text/csv'
    buffer = BytesIO()
    if fmt == 'xlsx':
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        book = Workbook()
        sheet = book.active
        sheet.title = 'ContractLens report'
        sheet.append(headers)
        for cell in sheet[1]:
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor='147D70')
        for row in rows:
            sheet.append([safe_cell(str(row.get(h, '') or '')) for h in headers])
        for col in sheet.columns:
            sheet.column_dimensions[col[0].column_letter].width = min(70, max(18, max(len(str(c.value or '')) for c in col[:30]) + 2))
        sheet.freeze_panes = 'A2'
        sheet.auto_filter.ref = sheet.dimensions
        book.save(buffer)
        return buffer.getvalue(), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    if fmt == 'docx':
        from docx import Document
        doc = Document()
        doc.add_heading(title, 0)
        doc.add_paragraph('ContractLens AI · Internal review material. AI interpretations require professional legal review.')
        for row in rows:
            for key, value in row.items():
                doc.add_paragraph(f'{key}: {value or "Not found"}')
            doc.add_paragraph('')
        doc.save(buffer)
        return buffer.getvalue(), 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors
    styles = getSampleStyleSheet()
    styles['Heading1'].textColor = colors.HexColor('#147d70')
    story = [Paragraph(escape(title), styles['Title']), Paragraph('ContractLens AI · Internal review material. Interpretations require professional legal review.', styles['BodyText']), Spacer(1, 18)]
    for i, row in enumerate(rows):
        story.append(Paragraph(f'Record {i+1}', styles['Heading2']))
        for key, value in row.items():
            story.append(Paragraph(f'<b>{escape(key)}:</b> {escape(str(value or "Not found")).replace(chr(10), "<br/>")}', styles['BodyText']))
        story.append(Spacer(1, 12))
    SimpleDocTemplate(buffer, title=title).build(story)
    return buffer.getvalue(), 'application/pdf'


def safe_cell(value):
    return "'" + value if value.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')) else value
