# -*- coding: utf-8 -*-
"""Create Chinese PDFs in memory; no model calls or resident data written to disk."""
from html import escape
from presentation import APP_NAME, display_text
from io import BytesIO
from pathlib import Path
import re
from threading import Lock

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import CondPageBreak, HRFlowable, LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle


ROOT = Path(__file__).resolve().parent
REGULAR = 'BijieNotoSansSC'
BOLD = 'BijieNotoSansSC-Bold'
PDF_LOCK = Lock()
PAGE_WIDTH = A4[0] - 36 * mm


def _fonts():
    if REGULAR not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(REGULAR, str(ROOT / 'NotoSansSC-Regular.ttf')))
        pdfmetrics.registerFont(TTFont(BOLD, str(ROOT / 'NotoSansSC-Bold.ttf')))
        pdfmetrics.registerFontFamily(REGULAR, normal=REGULAR, bold=BOLD, italic=REGULAR, boldItalic=BOLD)


def _inline(text):
    # Escape raw HTML first; only controlled formatting is generated below.
    text = escape(text, quote=False)
    saved = []

    def keep(value):
        saved.append(value)
        return '\x01' + str(len(saved) - 1) + '\x02'

    text = re.sub(r'`([^`]+)`', lambda m: keep(m.group(1)), text)

    def link(match):
        label, url = match.groups()
        if url.lower().startswith(('https://', 'http://')):
            return keep('<link href="' + escape(url.replace('&amp;', '&'), quote=True) + '" color="#000000">' + label + '</link>')
        return keep(label + ' (' + url + ')')

    text = re.sub(r'!?\[([^\]]*)\]\(([^\s)]+)\)', link, text)
    text = re.sub(r'\*\*(.+?)\*\*|__(.+?)__', lambda m: '<b>' + (m.group(1) or m.group(2)) + '</b>', text)
    text = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'<i>\1</i>', text)
    for i, value in enumerate(saved):
        text = text.replace('\x01' + str(i) + '\x02', value)
    return text


def _styles():
    body = ParagraphStyle('body', fontName=REGULAR, fontSize=11.5, leading=18.5,
                          textColor=colors.HexColor('#000000'), wordWrap='CJK',
                          alignment=TA_LEFT, spaceAfter=6, splitLongWords=True)
    return {
        'body': body,
        'h1': ParagraphStyle('h1', parent=body, fontName=BOLD, fontSize=18, leading=25,
                             textColor=colors.HexColor('#000000'), spaceBefore=8, spaceAfter=11, keepWithNext=True),
        'h2': ParagraphStyle('h2', parent=body, fontName=BOLD, fontSize=14, leading=21,
                             spaceBefore=10, spaceAfter=7, keepWithNext=True),
        'h3': ParagraphStyle('h3', parent=body, fontName=BOLD, fontSize=12, leading=19,
                             spaceBefore=7, spaceAfter=5, keepWithNext=True),
        'cell': ParagraphStyle('cell', parent=body, fontSize=10.5, leading=16, spaceAfter=0),
        'code': ParagraphStyle('code', parent=body, fontSize=10, leading=15, spaceAfter=3,
                              backColor=colors.HexColor('#f8f9fa')),
        'quote': ParagraphStyle('quote', parent=body, leftIndent=12, textColor=colors.HexColor('#000000')),
    }


def _cells(line):
    line = line.strip()
    if line.startswith('|'):
        line = line[1:]
    if line.endswith('|') and not line.endswith('\\|'):
        line = line[:-1]
    return [item.strip().replace('\\|', '|') for item in re.split(r'(?<!\\)\|', line)]


def _table_separator(line):
    cells = _cells(line)
    return bool(cells) and all(re.fullmatch(r':?-{3,}:?', value) for value in cells)


def _table(lines, styles):
    rows = [_cells(line) for line in lines]
    width = max(len(row) for row in rows)
    normalized = []
    for index, row in enumerate(rows):
        row = row + [''] * (width - len(row))
        normalized.append([Paragraph(('<b>' if index == 0 else '') + (_inline(cell) or ' ') + ('</b>' if index == 0 else ''), styles['cell']) for cell in row])
    table = LongTable(normalized, colWidths=[PAGE_WIDTH / width] * width, repeatRows=1,
                      hAlign='LEFT', splitByRow=1, splitInRow=1)
    table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f8f9fa')),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#e3e5e8')),
        ('LEFTPADDING', (0, 0), (-1, -1), 7), ('RIGHTPADDING', (0, 0), (-1, -1), 7),
        ('TOPPADDING', (0, 0), (-1, -1), 6), ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    return table


def _story(content):
    styles = _styles()
    # PDF text accepts tabs/newlines, but not XML control characters.
    content = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', content)
    lines = content.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    story = []
    paragraph = []
    in_code = False

    def flush():
        if paragraph:
            story.append(Paragraph('<br/>'.join(_inline(line) for line in paragraph), styles['body']))
            paragraph.clear()

    i = 0
    while i < len(lines):
        raw = lines[i]
        line = raw.strip()
        if line.startswith('```') or line.startswith('~~~'):
            flush()
            in_code = not in_code
            i += 1
            continue
        if in_code:
            story.append(Paragraph(escape(raw, quote=False) or ' ', styles['code']))
        elif not line:
            flush()
        elif i + 1 < len(lines) and '|' in line and _table_separator(lines[i + 1]):
            flush()
            table_lines = [line]
            i += 2
            while i < len(lines) and '|' in lines[i] and lines[i].strip():
                table_lines.append(lines[i])
                i += 1
            table = _table(table_lines, styles)
            if story and story[-1].getKeepWithNext():
                heading = story.pop()
                heading.keepWithNext = False
                # Reserve room for the heading and opening rows, then allow
                # the table to split across pages normally.
                story.extend([CondPageBreak(60 * mm), heading, table])
            else:
                story.append(table)
            story.append(Spacer(1, 8))
            continue
        elif re.fullmatch(r'([-*_])(?:\s*\1){2,}', line):
            flush()
            story.append(HRFlowable(width='100%', thickness=0.5, color=colors.HexColor('#e3e5e8'), spaceBefore=5, spaceAfter=8))
        elif re.match(r'^#{1,6}\s+', line):
            flush()
            match = re.match(r'^(#{1,6})\s+(.+?)\s*#*$', line)
            if match:
                style = 'h1' if len(match[1]) == 1 else 'h2' if len(match[1]) == 2 else 'h3'
                story.append(Paragraph(_inline(match[2]), styles[style]))
        elif re.match(r'^\s*(?:[-+*]|\d+[.)、])\s+', raw):
            flush()
            match = re.match(r'^(\s*)([-+*]|\d+[.)、])\s+(.+)$', raw)
            depth = min(len(match[1].expandtabs(4)), 16)
            style = ParagraphStyle('list', parent=styles['body'], leftIndent=15 + depth * 3, firstLineIndent=-12)
            prefix = '•' if match[2] in '-+*' else match[2]
            story.append(Paragraph(escape(prefix) + ' ' + _inline(match[3]), style))
        elif line.startswith('> '):
            flush()
            story.append(Paragraph(_inline(line[2:]), styles['quote']))
        else:
            paragraph.append(raw)
        i += 1
    flush()
    return story or [Paragraph(' ', styles['body'])]


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont(REGULAR, 9)
    canvas.setFillColor(colors.HexColor('#000000'))
    canvas.drawString(18 * mm, 12 * mm, APP_NAME)
    canvas.drawRightString(A4[0] - 18 * mm, 12 * mm, '第 {} 页'.format(doc.page))
    canvas.restoreState()


def make_pdf(content, *, title):
    """Return a complete PDF. Chinese fonts are embedded for phone/offline viewing."""
    if not isinstance(content, str) or not isinstance(title, str):
        raise TypeError('PDF content and title must be text')
    content, title = display_text(content), display_text(title)
    # ReportLab font subsetting has shared registries. Serialize only PDF builds.
    with PDF_LOCK:
        _fonts()
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm,
                                topMargin=17 * mm, bottomMargin=21 * mm, title=title,
                                author=APP_NAME, pageCompression=1, allowSplitting=1)
        doc.build(_story(content), onFirstPage=_footer, onLaterPages=_footer)
        return buffer.getvalue()
