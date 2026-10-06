import io
import os
import zipfile
import logging
from typing import Tuple, Optional, Set

logger = logging.getLogger("sarala.document_processing.detector")

SUPPORTED_DOCUMENT_TYPES: Set[str] = {"txt", "pdf", "docx", "md", "csv"}


class FileTypeDetector:
    """
    Layered file type detection strategy:
    1. Declared MIME type
    2. File extension
    3. Content magic bytes and structure inspection
    Prevents extension spoofing (e.g. PDF renamed to .txt, or EXE renamed to .pdf).
    """

    @classmethod
    def detect(
        cls,
        filename: str,
        content: bytes,
        declared_mime: Optional[str] = None,
    ) -> Tuple[bool, str, Optional[str]]:
        """
        Detects and validates document type.
        Returns: (is_supported: bool, detected_type: str, reason: Optional[str])
        """
        if not content:
            # Empty file check: determine from extension if valid text
            ext = cls._get_extension(filename)
            if ext in SUPPORTED_DOCUMENT_TYPES:
                return True, ext, None
            return False, ext or "unknown", "File is empty (0 bytes)."

        ext = cls._get_extension(filename)
        cleaned_mime = (declared_mime or "").split(";")[0].strip().lower()

        # Step 1: Magic byte inspection
        magic_type = cls._inspect_magic_bytes(content)

        # Step 2: Cross-verify magic signature with extension and MIME
        if ext == "pdf":
            if magic_type != "pdf":
                return False, "pdf", "Extension mismatch: File named with extension '.pdf' is missing %PDF- magic signature."
            return True, "pdf", None

        if ext == "docx":
            if magic_type != "zip_ooxml" or not cls._verify_docx_zip(content):
                return False, "docx", "Extension mismatch: File named with extension '.docx' is missing valid OpenXML ZIP signature."
            return True, "docx", None

        if magic_type == "pdf":
            if ext and ext not in ("pdf", ""):
                # E.g. document.pdf renamed to document.txt
                return False, "pdf", f"Extension mismatch: File contains PDF binary signature but is named with extension '.{ext}'."
            return True, "pdf", None

        elif magic_type == "zip_ooxml":
            # Could be docx or xlsx
            is_docx = cls._verify_docx_zip(content)
            if is_docx:
                if ext and ext not in ("docx", ""):
                    return False, "docx", f"Extension mismatch: File is an OpenXML Word document (.docx) but named with extension '.{ext}'."
                return True, "docx", None
            else:
                return False, "unsupported_ooxml", "ZIP/OOXML archive is not a Word (.docx) document."

        elif magic_type == "image":
            return False, "image", "Images are not directly supported for document text extraction in this pipeline."

        elif magic_type == "binary":
            return False, "binary", f"Binary or executable file format is not supported for document text extraction."

        # Step 3: Text file validation
        if ext in ("txt", "md", "csv"):
            # Check for binary null bytes
            if b"\x00" in content[:1024]:
                return False, ext, f"File with extension '.{ext}' contains binary null bytes and cannot be processed as text."
            return True, ext, None

        # Step 4: Unknown or unsupported extensions
        if ext in SUPPORTED_DOCUMENT_TYPES:
            return True, ext, None

        return False, ext or "unsupported", f"Unsupported document type: '.{ext}'."

    @staticmethod
    def _get_extension(filename: str) -> str:
        if not filename:
            return ""
        clean = filename.replace("\\", "/").split("/")[-1].strip()
        if "." in clean:
            return clean.rsplit(".", 1)[-1].lower()
        return ""

    @staticmethod
    def _inspect_magic_bytes(content: bytes) -> str:
        """Inspects magic byte prefix to categorize content."""
        if content.startswith(b"%PDF-"):
            return "pdf"
        elif content.startswith(b"PK\x03\x04"):
            return "zip_ooxml"
        elif content.startswith(b"\x89PNG\r\n\x1a\n"):
            return "image"
        elif content.startswith(b"\xff\xd8\xff"):
            return "image"
        elif len(content) >= 12 and content.startswith(b"RIFF") and content[8:12] == b"WEBP":
            return "image"
        elif content.startswith(b"GIF87a") or content.startswith(b"GIF89a"):
            return "image"
        elif content.startswith(b"MZ"):  # Windows executable
            return "binary"
        elif content.startswith(b"\x7fELF"):  # Linux executable
            return "binary"
        return "text_or_unknown"

    @staticmethod
    def _verify_docx_zip(content: bytes) -> bool:
        """Inspects ZIP container to verify docx internal structure."""
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as z:
                namelist = z.namelist()
                # A DOCX archive must contain word/document.xml or [Content_Types].xml
                if "word/document.xml" in namelist or any(n.startswith("word/") for n in namelist):
                    return True
        except Exception:
            return False
        return False
