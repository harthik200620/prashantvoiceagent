-- SQLite mirror of postgres/0002: embedding stored as JSON text so unit tests
-- can round-trip vectors. No tsvector on SQLite — lexical search is done by
-- the kb repository (tokenized scan; tenant KBs are ~30 rows).

ALTER TABLE kb_chunks ADD COLUMN embedding TEXT;
