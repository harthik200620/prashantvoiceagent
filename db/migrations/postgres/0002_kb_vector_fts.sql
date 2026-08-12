-- pgvector embeddings + lexical FTS fallback for kb_chunks.
-- 'simple' text-search config on purpose: the English stemmer mangles
-- Hinglish / romanized-Hindi tokens; 'simple' just lowercases + tokenizes.

CREATE EXTENSION IF NOT EXISTS vector;

ALTER TABLE kb_chunks ADD COLUMN embedding vector(768);

ALTER TABLE kb_chunks ADD COLUMN fts tsvector
  GENERATED ALWAYS AS (to_tsvector('simple', coalesce(title, '') || ' ' || chunk)) STORED;
