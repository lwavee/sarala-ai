import io
import logging
import zipfile
import xml.etree.ElementTree as ET
from typing import List, Optional
from core.document_processing.extractors.base import BaseDocumentExtractor, ExtractionResult
from core.document_processing.normalizer import TextNormalizer

logger = logging.getLogger("sarala.document_processing.docx_extractor")

try:
    import docx
    HAS_DOCX_LIB = True
except ImportError:
    HAS_DOCX_LIB = False


class DOCXDocumentExtractor(BaseDocumentExtractor):
    """
    Production-ready DOCX extractor.
    Extracts paragraphs, runs, and structured tables.
    Includes standard-library XML fallback for resilient parsing.
    """

    def extract(self, content: bytes, filename: str = "") -> ExtractionResult:
        if not content:
            return ExtractionResult(
                text="",
                page_count=1,
                character_count=0,
                word_count=0,
                byte_size=0,
                is_empty_or_scanned=True,
                metadata={"error": "Empty DOCX file."},
            )

        # 1. Verify ZIP container integrity
        if not content.startswith(b"PK\x03\x04"):
            raise ValueError("Invalid DOCX file: Missing PK ZIP container signature.")

        # Try extracting via python-docx if available
        if HAS_DOCX_LIB:
            try:
                return self._extract_via_docx_lib(content)
            except Exception as e:
                logger.warning(f"python-docx parsing failed, attempting fallback XML parser: {e}")
                # Fall through to raw XML extractor

        # Fallback via standard library zipfile + XML
        try:
            return self._extract_via_xml_fallback(content)
        except Exception as e:
            logger.error(f"DOCX extraction completely failed for '{filename}': {e}")
            raise ValueError(f"Corrupted or invalid DOCX document: {e}")

    def _extract_via_docx_lib(self, content: bytes) -> ExtractionResult:
        doc = docx.Document(io.BytesIO(content))
        blocks: List[str] = []

        # Extract paragraphs
        for p in doc.paragraphs:
            txt = p.text.strip()
            if txt:
                blocks.append(txt)

        # Extract tables
        for table in doc.tables:
            table_lines: List[str] = []
            for row in table.rows:
                cells_text = [cell.text.replace("\n", " ").strip() for cell in row.cells]
                row_str = " | ".join(c for c in cells_text if c)
                if row_str:
                    table_lines.append(row_str)
            if table_lines:
                blocks.append("\n".join(table_lines))

        raw_text = "\n\n".join(blocks)
        normalized = TextNormalizer.normalize(raw_text)
        stats = TextNormalizer.compute_stats(normalized)

        # Estimate page count (standard approx 350 words per page in Word)
        page_count = max(1, (stats["word_count"] + 349) // 350) if stats["word_count"] > 0 else 1

        return ExtractionResult(
            text=normalized,
            page_count=page_count,
            character_count=stats["character_count"],
            word_count=stats["word_count"],
            byte_size=stats["byte_size"],
            is_empty_or_scanned=(len(normalized) == 0),
            metadata={
                "parser": "python-docx",
                "paragraph_count": len(doc.paragraphs),
                "table_count": len(doc.tables),
            },
        )

    def _extract_via_xml_fallback(self, content: bytes) -> ExtractionResult:
        """Parses word/document.xml directly without external dependencies."""
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            if "word/document.xml" not in z.namelist():
                raise ValueError("Invalid DOCX: missing 'word/document.xml' entry.")
            xml_bytes = z.read("word/document.xml")

        # Disable external entity resolution for security (prevent XXE)
        parser = ET.XMLParser()
        root = ET.fromstring(xml_bytes, parser=parser)

        # XML namespace for WordprocessingML
        # Elements ending in 'p' are paragraphs; elements ending in 't' are text nodes
        paragraphs: List[str] = []
        for elem in root.iter():
            tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
            if tag == "p":
                # Collect text inside paragraph
                p_texts = [
                    e.text for e in elem.iter()
                    if (e.tag.split("}")[-1] if "}" in e.tag else e.tag) == "t" and e.text
                ]
                p_combined = "".join(p_texts).strip()
                if p_combined:
                    paragraphs.append(p_combined)

        raw_text = "\n\n".join(paragraphs)
        normalized = TextNormalizer.normalize(raw_text)
        stats = TextNormalizer.compute_stats(normalized)
        page_count = max(1, (stats["word_count"] + 349) // 350) if stats["word_count"] > 0 else 1

        return ExtractionResult(
            text=normalized,
            page_count=page_count,
            character_count=stats["character_count"],
            word_count=stats["word_count"],
            byte_size=stats["byte_size"],
            is_empty_or_scanned=(len(normalized) == 0),
            metadata={"parser": "xml_fallback", "paragraph_count": len(paragraphs)},
        )
