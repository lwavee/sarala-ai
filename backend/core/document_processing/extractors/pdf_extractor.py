import io
import logging
import PyPDF2
from typing import List, Dict, Any
from core.document_processing.extractors.base import BaseDocumentExtractor, ExtractionResult
from core.document_processing.normalizer import TextNormalizer

logger = logging.getLogger("sarala.document_processing.pdf_extractor")


class PDFDocumentExtractor(BaseDocumentExtractor):
    """
    Production-ready PDF text extractor using PyPDF2.
    Extracts text page-by-page while preserving page boundaries.
    Detects scanned / non-extractable PDFs without pretending OCR was performed.
    """

    def extract(self, content: bytes, filename: str = "") -> ExtractionResult:
        if not content:
            return ExtractionResult(
                text="",
                page_count=0,
                character_count=0,
                word_count=0,
                byte_size=0,
                is_empty_or_scanned=True,
                metadata={"error": "Empty PDF file."},
            )

        try:
            reader = PyPDF2.PdfReader(io.BytesIO(content))
        except Exception as e:
            logger.warning(f"Corrupt or unreadable PDF file '{filename}': {e}")
            raise ValueError(f"Invalid or corrupted PDF file: {e}")

        # Check encryption
        if getattr(reader, "is_encrypted", False):
            try:
                decrypted = reader.decrypt("")
                if decrypted == 0:
                    raise ValueError("PDF is password-protected and cannot be decrypted without credentials.")
            except Exception as e:
                raise ValueError(f"Password-protected or encrypted PDF: {e}")

        total_pages = len(reader.pages)
        if total_pages == 0:
            return ExtractionResult(
                text="",
                page_count=0,
                character_count=0,
                word_count=0,
                byte_size=0,
                is_empty_or_scanned=True,
                metadata={"page_count": 0, "note": "PDF has zero pages."},
            )

        extracted_pages: List[str] = []
        for idx, page in enumerate(reader.pages):
            try:
                page_text = page.extract_text() or ""
                normalized_page = TextNormalizer.normalize(page_text)
                if normalized_page:
                    extracted_pages.append(f"--- Page {idx + 1} ---\n{normalized_page}")
                else:
                    extracted_pages.append(f"--- Page {idx + 1} ---")
            except Exception as pe:
                logger.debug(f"Failed extracting text on PDF page {idx + 1}: {pe}")
                extracted_pages.append(f"--- Page {idx + 1} ---")

        full_text = "\n\n".join(extracted_pages)
        normalized_full = TextNormalizer.normalize(full_text)
        stats = TextNormalizer.compute_stats(normalized_full)

        # Check if actual text exists beyond page headers
        meaningful_chars = sum(len(p) for p in extracted_pages if not p.strip().startswith("--- Page ") or "\n" in p)
        is_scanned_or_empty = (meaningful_chars == 0 or stats["word_count"] == 0)

        metadata: Dict[str, Any] = {
            "page_count": total_pages,
            "is_scanned_or_empty": is_scanned_or_empty,
        }
        if is_scanned_or_empty:
            metadata["note"] = (
                "No extractable text found in PDF. Document may contain scanned images without OCR."
            )

        return ExtractionResult(
            text=normalized_full,
            page_count=total_pages,
            character_count=stats["character_count"],
            word_count=stats["word_count"],
            byte_size=stats["byte_size"],
            is_empty_or_scanned=is_scanned_or_empty,
            metadata=metadata,
        )
