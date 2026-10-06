import re
import unicodedata
from typing import Dict, Any, Tuple


class TextNormalizer:
    """
    Production-grade document text normalizer.
    Performs raw document extraction normalization:
    - Normalizes line endings (CRLF / CR -> LF)
    - Removes non-printable control characters and null bytes
    - Normalizes Unicode representations (NFKC)
    - Preserves meaningful indentation and whitespace
    - Collapses excessive blank lines (max 2 consecutive newlines)
    - Trims leading and trailing whitespace
    - DOES NOT lowercase text
    - DOES NOT remove punctuation
    - DOES NOT remove stop words
    """

    # Matches null bytes and control chars except \n (10) and \t (9)
    _CONTROL_CHARS_REGEX = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
    
    # Matches 3 or more consecutive newlines
    _EXCESSIVE_NEWLINES_REGEX = re.compile(r"\n{3,}")
    
    # Matches trailing whitespace on individual lines
    _TRAILING_WHITESPACE_REGEX = re.compile(r"[ \t]+$", re.MULTILINE)

    @classmethod
    def normalize(cls, raw_text: str) -> str:
        """Normalizes document text while strictly preserving content fidelity."""
        if not raw_text:
            return ""

        # 1. Normalize line endings to standard Unix LF
        text = raw_text.replace("\r\n", "\n").replace("\r", "\n")

        # 2. Unicode normalization (NFKC ensures consistent composite characters)
        text = unicodedata.normalize("NFKC", text)

        # 3. Strip null bytes and disallow harmful non-printable control characters
        text = cls._CONTROL_CHARS_REGEX.sub("", text)

        # 4. Strip trailing spaces/tabs on lines while preserving indentation
        text = cls._TRAILING_WHITESPACE_REGEX.sub("", text)

        # 5. Collapse excessive consecutive blank lines (limit to double newline for paragraphs)
        text = cls._EXCESSIVE_NEWLINES_REGEX.sub("\n\n", text)

        # 6. Trim leading and trailing outer whitespace
        return text.strip()

    @classmethod
    def compute_stats(cls, text: str) -> Dict[str, int]:
        """Calculates character, word, line, and byte statistics."""
        if not text:
            return {
                "character_count": 0,
                "word_count": 0,
                "line_count": 0,
                "byte_size": 0,
            }

        words = text.split()
        lines = text.split("\n")
        return {
            "character_count": len(text),
            "word_count": len(words),
            "line_count": len(lines),
            "byte_size": len(text.encode("utf-8")),
        }
