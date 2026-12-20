-- ResolveLoop schema. Applied by `python -m resolveloop.db.bootstrap` as the owner role.
-- Synthetic data only: every customer, account and transaction is generated (data/synth).

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS customers (
    customer_id     text PRIMARY KEY,
    name_token      text NOT NULL,          -- e.g. "Customer 7f3a"; no real names
    country         text NOT NULL,
    vulnerable_flag boolean NOT NULL DEFAULT false,
    created_at      date NOT NULL
);

CREATE TABLE IF NOT EXISTS accounts (
    account_id   text PRIMARY KEY,
    customer_id  text NOT NULL REFERENCES customers(customer_id),
    product      text NOT NULL,              -- Ferrow product label (current_account, ...)
    status       text NOT NULL CHECK (status IN ('open', 'restricted', 'closed')),
    opened_at    date NOT NULL,
    closed_at    date,
    balance_eur  numeric(12,2) NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS transactions (
    txn_id       text PRIMARY KEY,
    account_id   text NOT NULL REFERENCES accounts(account_id),
    customer_id  text NOT NULL REFERENCES customers(customer_id),   -- denormalised for RLS
    ts           timestamptz NOT NULL,
    amount_eur   numeric(12,2) NOT NULL CHECK (amount_eur >= 0),
    direction    text NOT NULL CHECK (direction IN ('debit', 'credit')),
    type         text NOT NULL,              -- card_payment, transfer_out, transfer_in, fee, ...
    merchant     text,
    status       text NOT NULL CHECK (status IN ('posted', 'pending', 'declined', 'returned', 'reversed')),
    fee_flag     boolean NOT NULL DEFAULT false,
    reference    text
);
CREATE INDEX IF NOT EXISTS transactions_customer_ts ON transactions (customer_id, ts);

CREATE TABLE IF NOT EXISTS promotions (
    promo_id        text PRIMARY KEY,
    customer_id     text NOT NULL REFERENCES customers(customer_id),
    account_id      text REFERENCES accounts(account_id),
    name            text NOT NULL,
    conditions      jsonb NOT NULL,
    conditions_met_at date,
    paid_at         date,
    amount_eur      numeric(12,2) NOT NULL
);

-- Seeded answers for evaluation. NEVER readable by the agent's read-only role.
CREATE TABLE IF NOT EXISTS cases (
    case_id        text PRIMARY KEY,
    complaint_id   text NOT NULL,
    customer_id    text NOT NULL REFERENCES customers(customer_id),
    received_date  date NOT NULL,
    expected       jsonb NOT NULL
);
-- Scrubbed narrative, so a deployed API can load seeded cases without local files.
-- Owner-only table: the agent's read-only role cannot read it.
ALTER TABLE cases ADD COLUMN IF NOT EXISTS narrative text;

CREATE TABLE IF NOT EXISTS policy_chunks (
    chunk_id   text PRIMARY KEY,
    policy_id  text NOT NULL,
    section    int NOT NULL,
    title      text NOT NULL,
    text       text NOT NULL,
    embedding  vector(384) NOT NULL
);
CREATE INDEX IF NOT EXISTS policy_chunks_embedding
    ON policy_chunks USING hnsw (embedding vector_cosine_ops);

-- The only writes the system makes, and only through the API's gate path.
CREATE TABLE IF NOT EXISTS approvals (
    thread_id   text PRIMARY KEY,           -- one agent run of one case
    case_id     text NOT NULL,
    status      text NOT NULL CHECK (status IN ('pending', 'approved', 'denied')),
    total_eur   numeric(12,2) NOT NULL,
    remedies    jsonb NOT NULL,
    requested_at timestamptz NOT NULL DEFAULT now(),
    approver    text,
    decided_at  timestamptz,
    note        text
);
CREATE INDEX IF NOT EXISTS approvals_status ON approvals (status, requested_at);

CREATE TABLE IF NOT EXISTS remedies_executed (
    id            bigserial PRIMARY KEY,
    thread_id     text NOT NULL,
    case_id       text NOT NULL,
    kind          text NOT NULL,
    amount_eur    numeric(12,2) NOT NULL,
    executed_at   timestamptz NOT NULL DEFAULT now(),
    approval_ref  text,                     -- approvals.thread_id when approval was required
    UNIQUE (thread_id, kind, amount_eur)    -- idempotent if a node is replayed
);

-- Case log: one row per agent run (thread), written when it completes or pauses and updated
-- when a reviewer decides. Feeds the console's Cases screen. Owner-only, like `cases`.
CREATE TABLE IF NOT EXISTS case_runs (
    thread_id     text PRIMARY KEY,
    case_id       text NOT NULL,
    customer_id   text NOT NULL,
    source        text NOT NULL CHECK (source IN ('seeded', 'new')),
    received_date date NOT NULL,
    status        text NOT NULL CHECK (status IN
                  ('completed', 'escalated', 'needs_approval', 'approved', 'denied')),
    outcome       text,                     -- upheld / partly_upheld / not_upheld / needs_review
    product       text,
    issue         text,
    flags         jsonb NOT NULL DEFAULT '[]',
    deadline_type text,
    due_date      date,
    total_eur     numeric(12,2),            -- remedies proposed
    paid_eur      numeric(12,2) NOT NULL DEFAULT 0,
    cost_usd      numeric(10,6),
    seconds       numeric(8,2),
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS case_runs_created ON case_runs (created_at DESC);

-- RBAC (ADR 0012): one row per person; the API key is stored as a SHA-256 hash only.
-- Owner-only. Roles and permissions are defined in resolveloop/rbac.py.
CREATE TABLE IF NOT EXISTS app_users (
    user_id      text PRIMARY KEY,
    display_name text NOT NULL,
    role         text NOT NULL CHECK (role IN ('handler', 'approver', 'auditor')),
    key_hash     text NOT NULL UNIQUE,
    active       boolean NOT NULL DEFAULT true,
    created_at   timestamptz NOT NULL DEFAULT now()
);
-- Who filed the case and who decided it (identity from the key, never from the request body).
ALTER TABLE approvals ADD COLUMN IF NOT EXISTS requested_by text;
ALTER TABLE approvals ADD COLUMN IF NOT EXISTS approver_id text;
ALTER TABLE case_runs ADD COLUMN IF NOT EXISTS filed_by text;

-- Row-level security: the read-only role sees one customer at a time, the one set in
-- `app.customer_id` for the current transaction (SET LOCAL by the SQL tool).
ALTER TABLE customers    ENABLE ROW LEVEL SECURITY;
ALTER TABLE accounts     ENABLE ROW LEVEL SECURITY;
ALTER TABLE transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE promotions   ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS one_customer ON customers;
DROP POLICY IF EXISTS one_customer ON accounts;
DROP POLICY IF EXISTS one_customer ON transactions;
DROP POLICY IF EXISTS one_customer ON promotions;
CREATE POLICY one_customer ON customers
    FOR SELECT TO resolveloop_ro USING (customer_id = current_setting('app.customer_id', true));
CREATE POLICY one_customer ON accounts
    FOR SELECT TO resolveloop_ro USING (customer_id = current_setting('app.customer_id', true));
CREATE POLICY one_customer ON transactions
    FOR SELECT TO resolveloop_ro USING (customer_id = current_setting('app.customer_id', true));
CREATE POLICY one_customer ON promotions
    FOR SELECT TO resolveloop_ro USING (customer_id = current_setting('app.customer_id', true));

-- Grants: read-only role gets SELECT on the allow-listed tables only (not cases, not approvals).
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM resolveloop_ro;
GRANT USAGE ON SCHEMA public TO resolveloop_ro;
GRANT SELECT ON customers, accounts, transactions, promotions, policy_chunks TO resolveloop_ro;
-- Role-level settings (statement_timeout 5s, default_transaction_read_only) are applied by
-- bootstrap.py as an admin, because ALTER ROLE needs CREATEROLE.
