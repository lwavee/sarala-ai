from typing import Dict, Optional, Type
from core.document_processing.extractors.base import BaseDocumentExtractor, ExtractionResult
from core.document_processing.extractors.text_extractor import TextDocumentExtractor
from core.document_processing.extractors.pdf_extractor import PDFDocumentExtractor
from core.document_processing.extractors.docx_extractor import DOCXDocumentExtractor


class DocumentExtractorRegistry:
    """Central registry mapping normalized document types to their extractors."""

    def __init__(self):
        self._extractors: Dict[str, BaseDocumentExtractor] = {}
        self._register_defaults()

    def _register_defaults(self):
        text_extractor = TextDocumentExtractor()
        pdf_extractor = PDFDocumentExtractor()
        docx_extractor = DOCXDocumentExtractor()

        # Text types
        self._extractors["txt"] = text_extractor
        self._extractors["md"] = text_extractor
        self._extractors["csv"] = text_extractor

        # Document types
        self._extractors["pdf"] = pdf_extractor
        self._extractors["docx"] = docx_extractor

    def register(self, file_type: str, extractor: BaseDocumentExtractor):
        """Registers a custom extractor for a given file type."""
        self._extractors[file_type.lower().strip()] = extractor

    def get_extractor(self, file_type: str) -> Optional[BaseDocumentExtractor]:
        """Retrieves the extractor for the given file type."""
        return self._extractors.get(file_type.lower().strip())

    def is_supported(self, file_type: str) -> bool:
        """Checks if a given file type has an active extractor."""
        return file_type.lower().strip() in self._extractors


extractor_registry = DocumentExtractorRegistry()
