import logging
from typing import Optional
from core.document_processing.extractors.base import BaseDocumentExtractor, ExtractionResult
from core.document_processing.normalizer import TextNormalizer

logger = logging.getLogger("sarala.document_processing.text_extractor")


class TextDocumentExtractor(BaseDocumentExtractor):
    """
    Extractor for plain text documents (TXT, MD, CSV, etc.).
    Safely decodes UTF-8 with fallbacks to avoid text corruption.
    """

    FALLBACK_ENCODINGS = ("utf-8", "utf-8-sig", "latin-1", "cp1252", "iso-8859-1")

    def extract(self, content: bytes, filename: str = "") -> ExtractionResult:
        if not content:
            return ExtractionResult(
                text="",
                page_count=1,
                character_count=0,
                word_count=0,
                byte_size=0,
                is_empty_or_scanned=True,
                metadata={"encoding": "empty"},
            )

        decoded_text: Optional[str] = None
        used_encoding: str = "utf-8"

        for enc in self.FALLBACK_ENCODINGS:
            try:
                decoded_text = content.decode(enc)
                used_encoding = enc
                break
            except UnicodeDecodeError:
                continue

        if decoded_text is None:
            # Fallback with replacement characters to prevent complete loss
            decoded_text = content.decode("utf-8", errors="replace")
            used_encoding = "utf-8-replace"

        normalized = TextNormalizer.normalize(decoded_text)
        stats = TextNormalizer.compute_stats(normalized)

        # Estimate pages based on standard ~3000 chars per page
        page_count = max(1, (len(normalized) + 2999) // 3000) if normalized else 1

        return ExtractionResult(
            text=normalized,
            page_count=page_count,
            character_count=stats["character_count"],
            word_count=stats["word_count"],
            byte_size=stats["byte_size"],
            is_empty_or_scanned=(len(normalized) == 0),
            metadata={"encoding": used_encoding, "line_count": stats["line_count"]},
        )
