import os
import base64
import logging
from typing import Optional, List, Dict, Any, Union
from dataclasses import dataclass, field

from core.services.user_file_service import user_file_service
from core.services.file_storage_service import file_storage_service
from core.services.document_processing_service import document_processing_service

logger = logging.getLogger("sarala.services.file_context")

IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}

DOCUMENT_EXTENSIONS = {"txt", "md", "csv", "pdf", "docx"}
MAX_DOCUMENT_CHARS = int(os.getenv("MAX_DOCUMENT_CONTEXT_CHARS", "14000"))


@dataclass
class PreparedFileContext:
    """Encapsulates prepared multimodal file attachments for AI orchestration."""
    attachment_ids: List[str] = field(default_factory=list)
    has_images: bool = False
    has_documents: bool = False
    has_unsupported: bool = False
    task_type: Optional[str] = None
    image_parts: List[Dict[str, Any]] = field(default_factory=list)
    raw_images: List[Dict[str, Any]] = field(default_factory=list)
    document_contexts: List[str] = field(default_factory=list)
    unsupported_notes: List[str] = field(default_factory=list)
    attachments_meta: List[Dict[str, Any]] = field(default_factory=list)

    def get_user_content(self, user_instruction: str) -> Union[str, List[Dict[str, Any]]]:
        """
        Formats the user prompt together with attachments:
        - If images are present, returns list of OpenAI-compatible content parts.
        - If only documents/text, returns formatted unified string.
        """
        doc_header = "\n\n".join(self.document_contexts).strip()
        unsupported_header = "\n\n".join(self.unsupported_notes).strip()

        context_prefix_parts = []
        if doc_header:
            context_prefix_parts.append(doc_header)
        if unsupported_header:
            context_prefix_parts.append(unsupported_header)

        prefix = "\n\n".join(context_prefix_parts).strip()

        if self.has_images:
            text_prompt = f"{prefix}\n\nUser Question/Instruction:\n{user_instruction}".strip() if prefix else user_instruction
            content_parts: List[Dict[str, Any]] = [{"type": "text", "text": text_prompt}]
            content_parts.extend(self.image_parts)
            return content_parts
        else:
            if prefix:
                return f"{prefix}\n\nUser Question/Instruction:\n{user_instruction}"
            return user_instruction

    def get_text_prompt_summary(self, user_instruction: str) -> str:
        """Returns a string-only representation of the prompt (for single-prompt models)."""
        content = self.get_user_content(user_instruction)
        if isinstance(content, list):
            texts = [part["text"] for part in content if part.get("type") == "text"]
            img_notes = [f"[Attached Image {i+1}]" for i in range(len(self.image_parts))]
            return f"{' '.join(img_notes)}\n{' '.join(texts)}".strip()
        return content


class FileContextBuilder:
    """
    Centralized Multimodal & Document File Context Builder.
    Converts user-owned file attachments into secure, normalized AI-ready context.
    Strictly verifies ownership: User A cannot attach or read User B's files.
    """

    def build_context(
        self,
        user_id: str,
        file_ids: List[str],
        user_instruction: str,
    ) -> PreparedFileContext:
        """
        Validates ownership and builds multimodal / document context for the given files.
        Raises PermissionError if any file does not belong to user_id.
        """
        result = PreparedFileContext(attachment_ids=file_ids)
        if not file_ids or not user_id:
            return result

        for fid in file_ids:
            if not fid:
                continue

            # 1. Authorize file strictly against authenticated user_id
            f_doc = user_file_service.get_file(user_id, fid)
            if not f_doc or f_doc.get("deleted_at"):
                logger.warning(f"Unauthorized file attachment attempt: user={user_id}, file={fid}")
                raise PermissionError(f"Attachment '{fid}' not found or access denied.")

            orig_name = f_doc.get("original_name", f"file_{fid}")
            ext = (f_doc.get("file_extension") or orig_name.rsplit(".", 1)[-1]).lower() if "." in orig_name else ""
            mime_type = f_doc.get("mime_type", "application/octet-stream")
            provider = f_doc.get("storage_provider", "local")
            key = f_doc.get("storage_key", "")

            result.attachments_meta.append({
                "id": fid,
                "original_name": orig_name,
                "file_extension": ext,
                "mime_type": mime_type,
                "size_bytes": f_doc.get("size_bytes", 0),
            })

            # 2. Category A: Images (Vision Input)
            if ext in IMAGE_EXTENSIONS or mime_type in IMAGE_MIME_TYPES:
                try:
                    img_bytes = file_storage_service.read_file(user_id, provider, key)
                    norm_mime = mime_type if mime_type in IMAGE_MIME_TYPES else f"image/{ext if ext != 'jpg' else 'jpeg'}"
                    b64_data = base64.b64encode(img_bytes).decode("ascii")
                    data_url = f"data:{norm_mime};base64,{b64_data}"

                    result.image_parts.append({
                        "type": "image_url",
                        "image_url": {
                            "url": data_url,
                            "detail": "auto",
                        },
                    })
                    result.raw_images.append({
                        "filename": orig_name,
                        "bytes": img_bytes,
                        "mime_type": norm_mime,
                    })
                    result.has_images = True
                    result.task_type = "vision"
                    logger.info(f"Prepared image attachment for vision: {orig_name} ({len(img_bytes)} bytes)")
                except Exception as ie:
                    logger.error(f"Failed to read image bytes for file {fid}: {ie}")
                    result.unsupported_notes.append(
                        f"[ATTACHED IMAGE: {orig_name} - Error reading image storage: {str(ie)}]"
                    )

            # 3. Category B: Text / Document Files
            elif ext in DOCUMENT_EXTENSIONS:
                try:
                    # Ensure document extraction pipeline has processed the file
                    proc_record = document_processing_service.process_file(user_id, fid)
                    content_data = document_processing_service.get_extracted_content(
                        user_id, fid, limit=MAX_DOCUMENT_CHARS
                    )

                    text_content = content_data.get("text", "") if content_data else ""
                    total_chars = content_data.get("total_characters", len(text_content)) if content_data else len(text_content)
                    has_more = content_data.get("has_more", False) if content_data else False
                    page_count = proc_record.get("page_count", 1)
                    word_count = proc_record.get("word_count", 0)

                    if not text_content.strip():
                        body_text = "[Document contains no extractable text or contains scanned image pages without OCR.]"
                    else:
                        body_text = text_content
                        if has_more:
                            body_text += f"\n\n[... Content truncated for model context limit. Displaying first {len(text_content)} of {total_chars} characters ...]"

                    doc_block = (
                        f"============================================================\n"
                        f"[ATTACHED DOCUMENT: {orig_name}]\n"
                        f"File Type: {ext.upper()} | Pages: {page_count} | Words: {word_count}\n"
                        f"------------------------------------------------------------\n"
                        f"{body_text}\n"
                        f"============================================================"
                    )
                    result.document_contexts.append(doc_block)
                    result.has_documents = True
                    logger.info(f"Prepared document attachment: {orig_name} ({word_count} words)")
                except Exception as de:
                    logger.error(f"Failed to process document attachment {fid}: {de}")
                    result.unsupported_notes.append(
                        f"[ATTACHED DOCUMENT: {orig_name} - Error processing document content: {str(de)}]"
                    )

            # 4. Category C: Unsupported File Types
            else:
                result.has_unsupported = True
                result.unsupported_notes.append(
                    f"[ATTACHED FILE: {orig_name} (Format: {ext.upper() if ext else 'Unknown'}, MIME: {mime_type}) - "
                    f"This file format is securely stored in your vault, but its content cannot be directly analyzed for vision or text extraction.]"
                )
                logger.info(f"Attachment is unsupported for content analysis: {orig_name} (.{ext})")

        return result


file_context_builder = FileContextBuilder()
