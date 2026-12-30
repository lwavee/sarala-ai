BEGIN;

ALTER TABLE public.knowledge_documents ADD COLUMN IF NOT EXISTS content_digest text;
CREATE UNIQUE INDEX IF NOT EXISTS uq_knowledge_documents_content_digest
  ON public.knowledge_documents (content_digest) WHERE content_digest IS NOT NULL;

CREATE OR REPLACE FUNCTION public.ingest_knowledge_document(document jsonb, chunks jsonb)
RETURNS void
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $$
DECLARE
  source public.knowledge_documents;
BEGIN
  source := jsonb_populate_record(NULL::public.knowledge_documents, document);
  INSERT INTO public.knowledge_documents (
    id, title, category, source_filename, total_chunks, file_size_bytes, created_by, content_digest
  ) VALUES (
    source.id, source.title, source.category, source.source_filename,
    jsonb_array_length(chunks), source.file_size_bytes, source.created_by, source.content_digest
  );

  INSERT INTO public.knowledge_chunks (
    id, document_id, chunk_index, content, keywords, token_count, metadata
  )
  SELECT chunk.id, source.id, chunk.chunk_index, chunk.content,
         chunk.keywords, chunk.token_count, chunk.metadata
  FROM jsonb_populate_recordset(NULL::public.knowledge_chunks, chunks) AS chunk;
END;
$$;

REVOKE EXECUTE ON FUNCTION public.ingest_knowledge_document(jsonb, jsonb) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.ingest_knowledge_document(jsonb, jsonb) TO service_role;

COMMIT;
