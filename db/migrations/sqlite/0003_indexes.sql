-- SQLite mirror of postgres/0003 (no GIN/HNSW; partial indexes ARE supported).

CREATE INDEX kb_chunks_client_idx ON kb_chunks (client_id);
CREATE UNIQUE INDEX kb_chunks_client_hash_idx ON kb_chunks (client_id, content_hash);

CREATE INDEX calls_client_started_idx ON calls (client_id, started_at DESC);
CREATE INDEX calls_agent_started_idx ON calls (agent_id, started_at DESC);
CREATE INDEX transcripts_call_turn_idx ON transcripts (call_id, turn);
CREATE INDEX leads_client_created_idx ON leads (client_id, created_at DESC);

CREATE INDEX bookings_slot_idx ON bookings (client_id, booking_date, booking_time)
  WHERE status IN ('tentative','confirmed');
CREATE INDEX bookings_phone_idx ON bookings (client_id, customer_phone);

CREATE INDEX agents_inbound_number_idx ON agents (inbound_number) WHERE inbound_number IS NOT NULL;
