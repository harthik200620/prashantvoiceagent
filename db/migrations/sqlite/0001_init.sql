-- Core schema (SQLite mirror of postgres/0001). Degradations:
-- uuid -> TEXT (generated app-side), timestamptz -> TEXT ISO-8601 (UTC, app-side),
-- jsonb -> TEXT (SQLAlchemy JSON), identity -> INTEGER AUTOINCREMENT.
-- CHECK constraints are kept (SQLite enforces them).

CREATE TABLE clients (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  slug TEXT NOT NULL UNIQUE,
  contact_email TEXT,
  contact_phone TEXT,
  billing_rate_inr_per_min NUMERIC NOT NULL DEFAULT 2.00,
  is_active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE agents (
  id TEXT PRIMARY KEY,
  client_id TEXT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  slug TEXT NOT NULL,
  persona_prompt TEXT NOT NULL DEFAULT '',
  language TEXT NOT NULL DEFAULT 'hinglish',
  voice_id TEXT,
  provider_config TEXT NOT NULL DEFAULT '{}',
  tools_enabled TEXT NOT NULL DEFAULT '[]',
  inbound_number TEXT,
  is_active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE (client_id, slug)
);

CREATE TABLE calls (
  id TEXT PRIMARY KEY,
  agent_id TEXT NOT NULL REFERENCES agents(id) ON DELETE RESTRICT,
  client_id TEXT NOT NULL REFERENCES clients(id) ON DELETE RESTRICT,
  room_name TEXT NOT NULL,
  direction TEXT NOT NULL DEFAULT 'inbound' CHECK (direction IN ('inbound','outbound','web','console')),
  caller_number TEXT,
  callee_number TEXT,
  started_at TEXT NOT NULL,
  ended_at TEXT,
  duration_s INTEGER,
  disposition TEXT,
  summary TEXT,
  cost_inr NUMERIC,
  cost_breakdown TEXT,
  latency_metrics TEXT,
  provider_usage TEXT,
  recording_url TEXT,
  error TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE transcripts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  call_id TEXT NOT NULL REFERENCES calls(id) ON DELETE CASCADE,
  turn INTEGER NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('user','assistant','system','tool')),
  text TEXT NOT NULL,
  ts TEXT NOT NULL,
  meta TEXT
);

CREATE TABLE leads (
  id TEXT PRIMARY KEY,
  client_id TEXT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
  agent_id TEXT REFERENCES agents(id) ON DELETE SET NULL,
  call_id TEXT REFERENCES calls(id) ON DELETE SET NULL,
  name TEXT,
  phone TEXT,
  email TEXT,
  intent TEXT,
  notes TEXT,
  status TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new','contacted','qualified','closed')),
  created_at TEXT NOT NULL
);

CREATE TABLE bookings (
  id TEXT PRIMARY KEY,
  client_id TEXT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
  agent_id TEXT REFERENCES agents(id) ON DELETE SET NULL,
  call_id TEXT REFERENCES calls(id) ON DELETE SET NULL,
  code TEXT UNIQUE,
  customer_name TEXT NOT NULL,
  customer_phone TEXT,
  party_size INTEGER NOT NULL CHECK (party_size > 0),
  booking_date TEXT NOT NULL,
  booking_time TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'confirmed'
    CHECK (status IN ('tentative','confirmed','cancelled','completed','no_show')),
  special_requests TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE kb_chunks (
  id TEXT PRIMARY KEY,
  client_id TEXT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
  source TEXT,
  title TEXT,
  chunk TEXT NOT NULL,
  content_hash TEXT,
  meta TEXT,
  created_at TEXT NOT NULL
);
