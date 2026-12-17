import base64
import html
import io
import json
import re
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.shared import Inches
from PIL import Image as PILImage, ImageOps
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image as PDFImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

CONTENT_TYPES = {
    "md": "text/markdown; charset=utf-8",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
    "epub": "application/epub+zip",
}


def read_asset(asset):
    with asset.file.open("rb") as stream:
        return stream.read()


def normalized_image(asset):
    source = io.BytesIO(read_asset(asset))
    with PILImage.open(source) as image:
        image = ImageOps.exif_transpose(image)
        if image.mode not in {"RGB", "RGBA"}:
            image = image.convert("RGBA" if "transparency" in image.info else "RGB")
        output = io.BytesIO()
        image.save(output, format="PNG")
        output.seek(0)
        return output


def book_sections(book):
    sections = []
    root = book.document if isinstance(book.document, dict) else {}
    if root.get("blocks"):
        sections.append((None, root.get("blocks", [])))
    for chapter in book.chapters.all():
        document = chapter.document if isinstance(chapter.document, dict) else {}
        sections.append((chapter.title, document.get("blocks", [])))
    return sections


def asset_map(book):
    return {str(asset.id): asset for asset in book.assets.all()}


def block_asset(block, assets):
    asset_id = block.get("assetId") if isinstance(block, dict) else None
    return assets.get(str(asset_id)) if asset_id else None


def table_rows(text):
    return [line.split("\t") for line in text.splitlines() if line.strip()]


def chart_data(text):
    try:
        value = json.loads(text)
        labels, values = value.get("labels"), value.get("values")
        if not isinstance(labels, list) or not isinstance(values, list) or len(labels) != len(values):
            return None
        if not all(isinstance(item, (int, float)) for item in values):
            return None
        return value
    except (ValueError, AttributeError):
        return None


def markdown_block(block, assets):
    kind = block.get("type", "paragraph")
    text = str(block.get("text", ""))
    asset = block_asset(block, assets)
    if kind == "heading":
        return f"## {text}"
    if kind == "quote":
        return "\n".join(f"> {line}" for line in text.splitlines())
    if kind == "formula":
        return f"$$\n{text}\n$$"
    if kind == "table":
        rows = table_rows(text)
        if not rows:
            return ""
        header = "| " + " | ".join(rows[0]) + " |"
        rule = "| " + " | ".join("---" for _ in rows[0]) + " |"
        body = ["| " + " | ".join(row) + " |" for row in rows[1:]]
        return "\n".join([header, rule, *body])
    if kind == "chart":
        data = chart_data(text)
        if not data:
            return text
        title = data.get("title", "Chart")
        rows = ["| " + str(label) + " | " + str(value) + " |" for label, value in zip(data["labels"], data["values"])]
        return f"**{title}**\n\n" + "\n".join(rows)
    if asset and kind in {"image", "drawing"}:
        encoded = base64.b64encode(read_asset(asset)).decode("ascii")
        return f"![{text or asset.original_filename}](data:{asset.content_type};base64,{encoded})"
    if asset and kind in {"audio", "video"}:
        encoded = base64.b64encode(read_asset(asset)).decode("ascii")
        return f"[{asset.original_filename}](data:{asset.content_type};base64,{encoded})"
    return text


def render_markdown(book, assets):
    parts = [f"# {book.title}"]
    if book.description:
        parts.extend(["", book.description])
    for title, blocks in book_sections(book):
        if title:
            parts.extend(["", f"# {title}"])
        for block in blocks:
            parts.extend(["", markdown_block(block, assets)])
    return "\n".join(parts).strip() + "\n"


def apply_docx_direction(document, rtl):
    if not rtl:
        return
    paragraphs = list(document.paragraphs)
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                paragraphs.extend(cell.paragraphs)
    for paragraph in paragraphs:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        paragraph_properties = paragraph._p.get_or_add_pPr()
        paragraph_properties.append(OxmlElement("w:bidi"))
        for run in paragraph.runs:
            run_properties = run._r.get_or_add_rPr()
            run_properties.append(OxmlElement("w:rtl"))
            run.font.name = "Arial"


def render_docx(book, assets):
    document = Document()
    document.add_heading(book.title, 0)
    if book.description:
        document.add_paragraph(book.description)
    for title, blocks in book_sections(book):
        if title:
            document.add_heading(title, level=1)
        for block in blocks:
            kind = block.get("type", "paragraph")
            text = str(block.get("text", ""))
            asset = block_asset(block, assets)
            if kind == "heading":
                document.add_heading(text, level=2)
            elif kind == "quote":
                paragraph = document.add_paragraph(text, style="Quote")
            elif kind == "table":
                rows = table_rows(text)
                if rows:
                    table = document.add_table(rows=0, cols=max(len(row) for row in rows))
                    table.style = "Light Shading Accent 1"
                    for row in rows:
                        cells = table.add_row().cells
                        for index, value in enumerate(row):
                            cells[index].text = value
            elif kind == "chart":
                data = chart_data(text)
                if data:
                    document.add_paragraph(data.get("title", "Chart"), style="Caption")
                    table = document.add_table(rows=1, cols=2)
                    table.style = "Light Shading Accent 1"
                    table.rows[0].cells[0].text = "Label"
                    table.rows[0].cells[1].text = "Value"
                    for label, value in zip(data["labels"], data["values"]):
                        cells = table.add_row().cells
                        cells[0].text = str(label)
                        cells[1].text = str(value)
                else:
                    document.add_paragraph(text)
            elif kind in {"image", "drawing"} and asset:
                document.add_picture(normalized_image(asset), width=Inches(5.5))
                if text:
                    document.add_paragraph(text, style="Caption")
            elif kind in {"audio", "video"} and asset:
                document.add_paragraph(f"{kind.title()}: {asset.original_filename}")
            elif kind == "formula":
                paragraph = document.add_paragraph(text)
                paragraph.style = "Quote"
            else:
                document.add_paragraph(text)
    apply_docx_direction(document, book.language.startswith("fa"))
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


def _rtl(text):
    if not re.search(r"[\u0600-\u06ff]", text):
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    except ImportError:
        return text


def render_pdf(book, assets):
    output = io.BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm)
    styles = getSampleStyleSheet()
    font_name = "Helvetica"
    font_path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    if font_path.exists() and "StoryLoomDejaVu" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("StoryLoomDejaVu", str(font_path)))
        font_name = "StoryLoomDejaVu"
    text_alignment = TA_RIGHT if book.language.startswith("fa") else TA_LEFT
    body = ParagraphStyle("StoryLoomBody", parent=styles["BodyText"], fontName=font_name, fontSize=9, leading=14, spaceAfter=7, alignment=text_alignment)
    heading = ParagraphStyle("StoryLoomHeading", parent=styles["Heading2"], fontName=font_name, fontSize=15, leading=20, spaceBefore=12, spaceAfter=8, alignment=text_alignment)
    title_style = ParagraphStyle("StoryLoomTitle", parent=styles["Title"], fontName=font_name, fontSize=23, leading=29, spaceAfter=14, alignment=text_alignment)
    story = [Paragraph(escape(_rtl(book.title)), title_style)]
    if book.description:
        story.append(Paragraph(escape(_rtl(book.description)), body))
    for title, blocks in book_sections(book):
        if title:
            story.append(Paragraph(escape(_rtl(title)), heading))
        for block in blocks:
            kind = block.get("type", "paragraph")
            text = str(block.get("text", ""))
            asset = block_asset(block, assets)
            if kind == "heading":
                story.append(Paragraph(escape(_rtl(text)), heading))
            elif kind in {"image", "drawing"} and asset:
                story.append(PDFImage(normalized_image(asset), width=150 * mm, height=95 * mm, kind="proportional"))
                if text:
                    story.append(Paragraph(escape(_rtl(text)), body))
            elif kind == "table":
                rows = table_rows(text)
                if rows:
                    table = Table([[Paragraph(escape(_rtl(cell)), body) for cell in row] for row in rows], repeatRows=1)
                    table.setStyle(TableStyle([
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e7dd")),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ]))
                    story.extend([table, Spacer(1, 8)])
            elif kind == "chart":
                data = chart_data(text)
                if data:
                    rows = [[str(data.get("title", "Chart")), ""] , ["Label", "Value"]]
                    rows.extend([[str(label), str(value)] for label, value in zip(data["labels"], data["values"])])
                    table = Table(rows, colWidths=[90 * mm, 60 * mm])
                    table.setStyle(TableStyle([
                        ("SPAN", (0, 0), (1, 0)),
                        ("BACKGROUND", (0, 0), (-1, 1), colors.HexColor("#e8e7dd")),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                    ]))
                    story.extend([table, Spacer(1, 8)])
                else:
                    story.append(Paragraph(escape(_rtl(text)), body))
            elif kind in {"audio", "video"} and asset:
                story.append(Paragraph(escape(_rtl(f"{kind.title()}: {asset.original_filename}")), body))
            else:
                story.append(Paragraph(escape(_rtl(text)).replace("\n", "<br/>"), body))
    doc.build(story)
    return output.getvalue()


def render_epub(book, assets):
    identifier = str(uuid.uuid4())
    manifest = ['<item id="content" href="content.xhtml" media-type="application/xhtml+xml"/>', '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>', '<item id="style" href="style.css" media-type="text/css"/>']
    spine = ['<itemref idref="content"/>']
    body = [f"<h1>{html.escape(book.title)}</h1>"]
    if book.description:
        body.append(f"<p>{html.escape(book.description)}</p>")
    used_assets = {}
    for title, blocks in book_sections(book):
        if title:
            body.append(f"<h2>{html.escape(title)}</h2>")
        for block in blocks:
            kind = block.get("type", "paragraph")
            text = str(block.get("text", ""))
            asset = block_asset(block, assets)
            escaped = html.escape(text)
            if kind == "heading":
                body.append(f"<h3>{escaped}</h3>")
            elif kind == "quote":
                body.append(f"<blockquote>{escaped}</blockquote>")
            elif kind == "formula":
                body.append(f'<p class="formula">{escaped}</p>')
            elif kind == "table":
                rows = table_rows(text)
                if rows:
                    body.append("<table><thead><tr>" + "".join(f"<th>{html.escape(cell)}</th>" for cell in rows[0]) + "</tr></thead><tbody>")
                    for row in rows[1:]:
                        body.append("<tr>" + "".join(f"<td>{html.escape(cell)}</td>" for cell in row) + "</tr>")
                    body.append("</tbody></table>")
            elif kind == "chart":
                data = chart_data(text)
                if data:
                    body.append(f"<h4>{html.escape(str(data.get('title', 'Chart')))}</h4><table><tbody>")
                    for label, value in zip(data["labels"], data["values"]):
                        body.append(f"<tr><th>{html.escape(str(label))}</th><td>{html.escape(str(value))}</td></tr>")
                    body.append("</tbody></table>")
                else:
                    body.append(f"<p>{escaped}</p>")
            elif asset and kind in {"image", "drawing", "audio", "video"}:
                filename = f"asset-{asset.id}{Path(asset.original_filename).suffix.lower()}"
                used_assets[filename] = asset
                if kind in {"image", "drawing"}:
                    body.append(f'<figure><img src="assets/{filename}" alt="{escaped}"/><figcaption>{escaped}</figcaption></figure>')
                else:
                    tag = "audio" if kind == "audio" else "video"
                    body.append(f'<{tag} controls="controls"><source src="assets/{filename}" type="{html.escape(asset.content_type)}"/></{tag}>')
            else:
                body.append(f"<p>{escaped.replace(chr(10), '<br/>')}</p>")
    xhtml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<!DOCTYPE html><html xmlns="http://www.w3.org/1999/xhtml" lang="' + html.escape(book.language) + '">'
        '<head><title>' + html.escape(book.title) + '</title><link rel="stylesheet" type="text/css" href="style.css"/></head>'
        '<body dir="' + ("rtl" if book.language.startswith("fa") else "ltr") + '">' + "".join(body) + '</body></html>'
    )
    nav = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<!DOCTYPE html><html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">'
        '<head><title>Navigation</title></head><body><nav epub:type="toc"><ol><li><a href="content.xhtml">'
        + html.escape(book.title) + '</a></li></ol></nav></body></html>'
    )
    manifest.extend(
        f'<item id="asset{index}" href="assets/{filename}" media-type="{html.escape(asset.content_type)}"/>'
        for index, (filename, asset) in enumerate(used_assets.items())
    )
    opf = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="book-id" prefix="dcterms: http://purl.org/dc/terms/">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:identifier id="book-id">{identifier}</dc:identifier><dc:title>{html.escape(book.title)}</dc:title>'
        f'<dc:language>{html.escape(book.language)}</dc:language><meta property="dcterms:modified">{datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}</meta>'
        '</metadata><manifest>' + "".join(manifest) + '</manifest><spine>' + "".join(spine) + '</spine></package>'
    )
    container = (
        '<?xml version="1.0"?>'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'
    )
    css = "body{font-family:serif;line-height:1.55;margin:5%}img{max-width:100%;height:auto}table{border-collapse:collapse;width:100%}td,th{border:1px solid #999;padding:.4em}.formula{text-align:center}"
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        archive.writestr("META-INF/container.xml", container)
        archive.writestr("OEBPS/content.xhtml", xhtml)
        archive.writestr("OEBPS/nav.xhtml", nav)
        archive.writestr("OEBPS/content.opf", opf)
        archive.writestr("OEBPS/style.css", css)
        for filename, asset in used_assets.items():
            archive.writestr(f"OEBPS/assets/{filename}", read_asset(asset))
    return output.getvalue()


def render_export(book, file_format, assets):
    if file_format == "md":
        return render_markdown(book, assets).encode("utf-8"), CONTENT_TYPES[file_format], "md"
    if file_format == "docx":
        return render_docx(book, assets), CONTENT_TYPES[file_format], "docx"
    if file_format == "pdf":
        return render_pdf(book, assets), CONTENT_TYPES[file_format], "pdf"
    if file_format == "epub":
        return render_epub(book, assets), CONTENT_TYPES[file_format], "epub"
    raise ValueError("Unsupported export format.")
