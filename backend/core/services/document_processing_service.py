import logging
import time
import uuid
from typing import Optional, Dict, Any, Tuple

from core.supabase_client import supabase_manager
from core.services.user_file_service import user_file_service
from core.services.file_storage_service import file_storage_service
from core.document_processing.detector import FileTypeDetector
from core.document_processing.extractors.registry import extractor_registry
from core.document_processing.normalizer import TextNormalizer

logger = logging.getLogger("sarala.services.document_processing")

PROCESSING_VERSION = "1.0.0"


class DocumentProcessingService:
    """
    Manages document text extraction and processing lifecycle.
    Persists processing state and extracted content to Supabase table
    'document_processing_records' with resilient dual-database in-memory fallback.
    Enforces strict user isolation: record.user_id == authenticated MongoDB user_id.
    """

    def __init__(self):
        # In-memory user-partitioned cache: Dict[user_id, Dict[file_id, record_dict]]
        self._records: Dict[str, Dict[str, Dict[str, Any]]] = {}

    def get_record(self, user_id: str, file_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves processing record if owned strictly by authenticated user_id."""
        if not user_id or not file_id:
            return None

        if supabase_manager.is_connected and supabase_manager.client:
            try:
                tbl: Any = supabase_manager.table("document_processing_records")
                if tbl is not None:
                    res: Any = (
                        tbl.select("*")
                        .eq("file_id", file_id)
                        .eq("user_id", user_id)
                        .execute()
                    )
                    if res and isinstance(res.data, list) and len(res.data) > 0:
                        doc = res.data[0]
                        self._records.setdefault(user_id, {})[file_id] = doc
                        return doc
            except Exception as e:
                logger.debug(f"Supabase get_record failed for file {file_id}: {e}")

        return self._records.get(user_id, {}).get(file_id)

    def _save_record(self, user_id: str, file_id: str, record: Dict[str, Any]) -> Dict[str, Any]:
        """Upserts processing record in Supabase and syncs in-memory store."""
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        record["updated_at"] = now
        if "created_at" not in record:
            record["created_at"] = now
        if "id" not in record:
            record["id"] = str(uuid.uuid4())

        record["user_id"] = user_id
        record["file_id"] = file_id

        if supabase_manager.is_connected and supabase_manager.client:
            try:
                tbl: Any = supabase_manager.table("document_processing_records")
                if tbl is not None:
                    res: Any = tbl.upsert(record, on_conflict="file_id").execute()
                    if res and isinstance(res.data, list) and len(res.data) > 0:
                        record = res.data[0]
            except Exception as e:
                logger.debug(f"Supabase upsert processing record failed for file {file_id}: {e}")

        self._records.setdefault(user_id, {})[file_id] = record
        return record

    def process_file(
        self,
        user_id: str,
        file_id: str,
        force: bool = False,
    ) -> Dict[str, Any]:
        """
        Executes end-to-end document processing pipeline:
        1. Authenticate ownership and active status of file.
        2. Prevent duplicate concurrent processing.
        3. Check idempotency (return completed unless force=True).
        4. Read file binary securely from storage provider.
        5. Layered file type and spoofing detection.
        6. Route to appropriate extractor (TXT, PDF, DOCX).
        7. Normalize extracted text and compute statistics.
        8. Persist extracted content and metadata.
        9. Synchronize file status on user_files.
        """
        # 1. Authorize file access strictly for current_user
        file_doc = user_file_service.get_file(user_id, file_id)
        if not file_doc or file_doc.get("deleted_at"):
            logger.warning(f"Unauthorized or missing file processing attempt: user={user_id}, file={file_id}")
            raise FileNotFoundError("File not found or access denied.")

        existing = self.get_record(user_id, file_id)
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        # 2. Idempotency & concurrency check
        if existing:
            current_status = existing.get("processing_status")
            if current_status == "processing" and not force:
                logger.info(f"File {file_id} is already currently being processed.")
                return existing

            if current_status == "completed" and not force:
                logger.info(f"File {file_id} already completed processing. Returning cached record.")
                return existing

        # 3. Mark state as processing
        record = existing or {
            "id": str(uuid.uuid4()),
            "file_id": file_id,
            "user_id": user_id,
            "created_at": now,
        }
        record.update({
            "processing_status": "processing",
            "processing_started_at": now,
            "processing_completed_at": None,
            "processing_error": None,
            "processing_version": PROCESSING_VERSION,
        })
        self._save_record(user_id, file_id, record)
        user_file_service.update_file(user_id, file_id, {"status": "processing"})

        # 4. Read file bytes from storage
        storage_provider = file_doc.get("storage_provider", "local")
        storage_key = file_doc.get("storage_key", "")
        original_name = file_doc.get("original_name", "")
        mime_type = file_doc.get("mime_type", "")

        try:
            content = file_storage_service.read_file(
                user_id=user_id,
                storage_provider=storage_provider,
                storage_key=storage_key,
            )
        except Exception as e:
            error_msg = f"Failed to retrieve file content from storage: {e}"
            logger.error(f"Storage read failure during processing: {error_msg}")
            return self._fail_processing(user_id, file_id, record, error_msg)

        # 5. Layered file type detection
        is_supported, detected_type, detection_reason = FileTypeDetector.detect(
            filename=original_name,
            content=content,
            declared_mime=mime_type,
        )

        record["detected_file_type"] = detected_type

        if not is_supported:
            if "Extension mismatch" in (detection_reason or "") or "null bytes" in (detection_reason or ""):
                # Spoofing or corrupted file format
                return self._fail_processing(
                    user_id, file_id, record, detection_reason or "File format validation failed.", detected_type
                )
            else:
                # Unsupported document format (e.g. image, audio, binary)
                return self._unsupported_processing(
                    user_id, file_id, record, detection_reason or "Document type not supported for text extraction.", detected_type
                )

        # 6. Look up appropriate extractor
        extractor = extractor_registry.get_extractor(detected_type)
        if not extractor:
            return self._unsupported_processing(
                user_id, file_id, record, f"No registered extractor for document type '.{detected_type}'.", detected_type
            )

        # 7. Extract content
        try:
            extraction_result = extractor.extract(content, original_name)
        except Exception as e:
            error_msg = f"Extraction failure for {detected_type.upper()}: {str(e)}"
            logger.warning(f"Error during document extraction for file {file_id}: {error_msg}")
            return self._fail_processing(user_id, file_id, record, error_msg, detected_type)

        # 8. Success: Persist extracted content and metadata
        completed_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        record.update({
            "processing_status": "completed",
            "detected_file_type": detected_type,
            "extracted_text": extraction_result.text,
            "extracted_text_size": extraction_result.byte_size,
            "page_count": extraction_result.page_count,
            "character_count": extraction_result.character_count,
            "word_count": extraction_result.word_count,
            "processing_error": extraction_result.metadata.get("note") if extraction_result.is_empty_or_scanned else None,
            "processing_completed_at": completed_at,
        })

        saved = self._save_record(user_id, file_id, record)
        user_file_service.update_file(user_id, file_id, {"status": "ready"})
        logger.info(
            f"Document processing completed: file_id={file_id}, user_id={user_id}, "
            f"type={detected_type}, pages={extraction_result.page_count}, words={extraction_result.word_count}"
        )
        return saved

    def _fail_processing(
        self,
        user_id: str,
        file_id: str,
        record: Dict[str, Any],
        error_msg: str,
        detected_type: str = "",
    ) -> Dict[str, Any]:
        """Records failed processing state."""
        completed_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        record.update({
            "processing_status": "failed",
            "detected_file_type": detected_type,
            "processing_error": error_msg,
            "processing_completed_at": completed_at,
        })
        saved = self._save_record(user_id, file_id, record)
        user_file_service.update_file(user_id, file_id, {"status": "failed"})
        logger.warning(f"Document processing failed: file_id={file_id}, error={error_msg}")
        return saved

    def _unsupported_processing(
        self,
        user_id: str,
        file_id: str,
        record: Dict[str, Any],
        reason: str,
        detected_type: str = "",
    ) -> Dict[str, Any]:
        """Records unsupported document processing state."""
        completed_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        record.update({
            "processing_status": "unsupported",
            "detected_file_type": detected_type,
            "processing_error": reason,
            "processing_completed_at": completed_at,
        })
        saved = self._save_record(user_id, file_id, record)
        user_file_service.update_file(user_id, file_id, {"status": "unsupported"})
        logger.info(f"Document type unsupported for extraction: file_id={file_id}, type={detected_type}")
        return saved

    def get_extracted_content(
        self,
        user_id: str,
        file_id: str,
        offset: int = 0,
        limit: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieves extracted text with pagination and safety limits.
        Enforces user ownership.
        """
        file_doc = user_file_service.get_file(user_id, file_id)
        if not file_doc or file_doc.get("deleted_at"):
            return None

        record = self.get_record(user_id, file_id)
        if not record:
            return None

        full_text = record.get("extracted_text") or ""
        total_len = len(full_text)

        if offset < 0:
            offset = 0

        if limit is not None and limit > 0:
            sliced = full_text[offset : offset + limit]
            has_more = (offset + limit) < total_len
        else:
            sliced = full_text[offset:]
            has_more = False

        return {
            "file_id": file_id,
            "processing_status": record.get("processing_status"),
            "detected_file_type": record.get("detected_file_type"),
            "text": sliced,
            "offset": offset,
            "length": len(sliced),
            "total_characters": total_len,
            "has_more": has_more,
            "page_count": record.get("page_count", 0),
            "word_count": record.get("word_count", 0),
        }

    def delete_record(self, user_id: str, file_id: str) -> bool:
        """Deletes document processing record for user."""
        if supabase_manager.is_connected and supabase_manager.client:
            try:
                tbl: Any = supabase_manager.table("document_processing_records")
                if tbl is not None:
                    tbl.delete().eq("file_id", file_id).eq("user_id", user_id).execute()
            except Exception as e:
                logger.debug(f"Supabase delete processing record error: {e}")

        if user_id in self._records and file_id in self._records[user_id]:
            del self._records[user_id][file_id]
            return True
        return False


document_processing_service = DocumentProcessingService()
