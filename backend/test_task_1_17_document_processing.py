#!/usr/bin/env python3
"""
TASK 1.17 — Document Processing Test Helpers & Extractor Verification
Provides sample builders for PDF and DOCX, plus unit tests for document processing.
"""

import io
import zipfile
from typing import List
from core.document_processing.extractors.pdf_extractor import PDFDocumentExtractor
from core.document_processing.extractors.docx_extractor import DOCXDocumentExtractor
from core.document_processing.extractors.text_extractor import TextDocumentExtractor


def build_sample_pdf(text: str = "Invoice #INV-9921-2026. Total Amount: 450.") -> bytes:
    """Generates a valid standard PDF byte stream containing the text."""
    body = b"%PDF-1.4\n"
    offsets = [0]
    offsets.append(len(body))
    body += b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
    offsets.append(len(body))
    body += b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
    offsets.append(len(body))
    body += b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
    offsets.append(len(body))
    # Escape parentheses in PDF text string
    escaped_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream_content = f"BT /F1 12 Tf 50 700 Td ({escaped_text}) Tj ET".encode("latin1")
    body += b"4 0 obj\n<< /Length " + str(len(stream_content)).encode("ascii") + b" >>\nstream\n" + stream_content + b"\nendstream\nendobj\n"
    offsets.append(len(body))
    body += b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
    xref_offset = len(body)
    body += b"xref\n0 6\n0000000000 65535 f \n"
    for off in offsets[1:]:
        body += f"{off:010d} 00000 n \n".encode("ascii")
    body += b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n" + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    return body


def build_sample_docx(paragraphs: List[str]) -> bytes:
    """Generates a valid standard DOCX byte stream containing the given paragraphs."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        body_xml = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
        doc_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:body>{body_xml}</w:body>
</w:document>"""
        z.writestr("word/document.xml", doc_xml)
        z.writestr("[Content_Types].xml", """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="xml" ContentType="application/xml"/>
</Types>""")
    return buf.getvalue()


def run_tests():
    print("Testing document extractors...")
    # 1. PDF
    pdf_bytes = build_sample_pdf("Invoice #INV-9921-2026. Total Amount: $450.")
    pdf_ext = PDFDocumentExtractor()
    res_pdf = pdf_ext.extract(pdf_bytes, "invoice.pdf")
    assert "INV-9921-2026" in res_pdf.text, f"PDF extraction failed: {res_pdf.text}"
    print("  [PASS] PDF extractor")

    # 2. DOCX
    docx_bytes = build_sample_docx(["Skills: Python, FastAPI, Next.js."])
    docx_ext = DOCXDocumentExtractor()
    res_docx = docx_ext.extract(docx_bytes, "resume.docx")
    assert "FastAPI" in res_docx.text, f"DOCX extraction failed: {res_docx.text}"
    print("  [PASS] DOCX extractor")

    # 3. TXT
    txt_bytes = b"Hello world text document."
    txt_ext = TextDocumentExtractor()
    res_txt = txt_ext.extract(txt_bytes, "sample.txt")
    assert "Hello world" in res_txt.text
    print("  [PASS] TXT extractor")

    print("All document extractor tests passed!")
    return True


if __name__ == "__main__":
    run_tests()
