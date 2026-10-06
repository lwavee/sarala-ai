from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Any, Optional


@dataclass
class ExtractionResult:
    """Standardized result returned by all document extractors."""
    text: str
    page_count: int = 1
    character_count: int = 0
    word_count: int = 0
    byte_size: int = 0
    is_empty_or_scanned: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseDocumentExtractor(ABC):
    """Abstract base class for document format extractors."""

    @abstractmethod
    def extract(self, content: bytes, filename: str = "") -> ExtractionResult:
        """
        Extracts and normalizes text from binary file content.
        Raises an exception or handles errors with descriptive messages.
        """
        pass
