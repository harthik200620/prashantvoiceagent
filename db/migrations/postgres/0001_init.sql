-- Core schema (Postgres). Vector/FTS features are added in 0002/0003.

CREATE TABLE clients (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  slug text NOT NULL UNIQUE,
  contact_email text,
  contact_phone text,
  billing_rate_inr_per_min numeric(8,2) NOT NULL DEFAULT 2.00,
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE agents (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  client_id uuid NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
  name text NOT NULL,
  slug text NOT NULL,
  persona_prompt text NOT NULL DEFAULT '',
  language text NOT NULL DEFAULT 'hinglish',
  voice_id text,
  provider_config jsonb NOT NULL DEFAULT '{}'::jsonb,
  tools_enabled jsonb NOT NULL DEFAULT '[]'::jsonb,
  inbound_number text,
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (client_id, slug)
);

CREATE TABLE calls (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  agent_id uuid NOT NULL REFERENCES agents(id) ON DELETE RESTRICT,
  client_id uuid NOT NULL REFERENCES clients(id) ON DELETE RESTRICT,
  room_name text NOT NULL,
  direction text NOT NULL DEFAULT 'inbound' CHECK (direction IN ('inbound','outbound','web','console')),
  caller_number text,
  callee_number text,
  started_at timestamptz NOT NULL DEFAULT now(),
  ended_at timestamptz,
  duration_s integer,
  disposition text,
  summary text,
  cost_inr numeric(10,4),
  cost_breakdown jsonb,
  latency_metrics jsonb,
  provider_usage jsonb,
  recording_url text,
  error text,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE transcripts (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  call_id uuid NOT NULL REFERENCES calls(id) ON DELETE CASCADE,
  turn integer NOT NULL,
  role text NOT NULL CHECK (role IN ('user','assistant','system','tool')),
  text text NOT NULL,
  ts timestamptz NOT NULL DEFAULT now(),
  meta jsonb
);

CREATE TABLE leads (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  client_id uuid NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
  agent_id uuid REFERENCES agents(id) ON DELETE SET NULL,
  call_id uuid REFERENCES calls(id) ON DELETE SET NULL,
  name text,
  phone text,
  email text,
  intent text,
  notes text,
  status text NOT NULL DEFAULT 'new' CHECK (status IN ('new','contacted','qualified','closed')),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE bookings (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  client_id uuid NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
  agent_id uuid REFERENCES agents(id) ON DELETE SET NULL,
  call_id uuid REFERENCES calls(id) ON DELETE SET NULL,
  code text UNIQUE,
  customer_name text NOT NULL,
  customer_phone text,
  party_size integer NOT NULL CHECK (party_size > 0),
  booking_date date NOT NULL,
  booking_time time NOT NULL,
  status text NOT NULL DEFAULT 'confirmed'
    CHECK (status IN ('tentative','confirmed','cancelled','completed','no_show')),
  special_requests text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE kb_chunks (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  client_id uuid NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
  source text,
  title text,
  chunk text NOT NULL,
  content_hash text,
  meta jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);
