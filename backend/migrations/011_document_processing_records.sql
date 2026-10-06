-- ==============================================================================
-- SARALA AI: MIGRATION 011 - DOCUMENT PROCESSING PIPELINE FOUNDATION
-- ==============================================================================
-- TASK 1.17: Document Processing Records Table & Processing Metadata
-- Associates extracted document content, status, and metadata with user_files.
-- Enforces canonical user_id ownership and idempotent single-record-per-file.
-- ==============================================================================

-- 1. DOCUMENT PROCESSING RECORDS TABLE
CREATE TABLE IF NOT EXISTS public.document_processing_records (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  file_id UUID NOT NULL REFERENCES public.user_files(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL REFERENCES public.profiles(user_id) ON DELETE CASCADE,
  processing_status TEXT NOT NULL DEFAULT 'pending',
  detected_file_type TEXT NOT NULL DEFAULT '',
  extracted_text TEXT DEFAULT '',
  extracted_text_size BIGINT DEFAULT 0,
  page_count INT DEFAULT 0,
  character_count INT DEFAULT 0,
  word_count INT DEFAULT 0,
  processing_error TEXT,
  processing_version TEXT DEFAULT '1.0.0',
  processing_started_at TIMESTAMPTZ,
  processing_completed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  CONSTRAINT uq_document_processing_file UNIQUE (file_id)
);

-- Ensure columns exist if table was already created in earlier versions
ALTER TABLE public.document_processing_records ADD COLUMN IF NOT EXISTS processing_error TEXT;
ALTER TABLE public.document_processing_records ADD COLUMN IF NOT EXISTS processing_version TEXT DEFAULT '1.0.0';
ALTER TABLE public.document_processing_records ADD COLUMN IF NOT EXISTS processing_started_at TIMESTAMPTZ;
ALTER TABLE public.document_processing_records ADD COLUMN IF NOT EXISTS processing_completed_at TIMESTAMPTZ;

-- 2. INDEXES
CREATE INDEX IF NOT EXISTS idx_doc_proc_user_id ON public.document_processing_records(user_id);
CREATE INDEX IF NOT EXISTS idx_doc_proc_file_id ON public.document_processing_records(file_id);
CREATE INDEX IF NOT EXISTS idx_doc_proc_status ON public.document_processing_records(processing_status);
CREATE INDEX IF NOT EXISTS idx_doc_proc_created_at ON public.document_processing_records(created_at);
