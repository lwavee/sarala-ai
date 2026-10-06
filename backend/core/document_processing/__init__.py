from core.document_processing.normalizer import TextNormalizer
from core.document_processing.detector import FileTypeDetector, SUPPORTED_DOCUMENT_TYPES
from core.document_processing.extractors import (
    BaseDocumentExtractor,
    ExtractionResult,
    TextDocumentExtractor,
    PDFDocumentExtractor,
    DOCXDocumentExtractor,
    DocumentExtractorRegistry,
    extractor_registry,
)

__all__ = [
    "TextNormalizer",
    "FileTypeDetector",
    "SUPPORTED_DOCUMENT_TYPES",
    "BaseDocumentExtractor",
    "ExtractionResult",
    "TextDocumentExtractor",
    "PDFDocumentExtractor",
    "DOCXDocumentExtractor",
    "DocumentExtractorRegistry",
    "extractor_registry",
]
