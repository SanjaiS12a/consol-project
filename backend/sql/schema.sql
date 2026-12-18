-- TextileOS Phase 1 PostgreSQL Schema
-- Covers: users, customers, orders, production_stages, fabric_stock, payments, sync_events, audit_logs

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(64) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('owner', 'manager', 'stage_lead')),
    assigned_stage VARCHAR(20) NULL CHECK (
        assigned_stage IS NULL
        OR assigned_stage IN ('cutting', 'printing', 'stitching', 'finishing', 'packing')
    ),
    preferred_language VARCHAR(8) NOT NULL DEFAULT 'ta' CHECK (preferred_language IN ('ta', 'en')),
    password_hash TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS customers (
    id SERIAL PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    city VARCHAR(100) NOT NULL DEFAULT 'Kerala',
    phone VARCHAR(30) NULL,
    gst_number VARCHAR(32) NULL,
    credit_limit_inr NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (credit_limit_inr >= 0),
    notes TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    order_code VARCHAR(32) NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    style_name VARCHAR(120) NOT NULL DEFAULT 'Round-Neck T-Shirt',
    color VARCHAR(60) NOT NULL DEFAULT 'Black',
    fabric_gsm INTEGER NOT NULL DEFAULT 180 CHECK (fabric_gsm > 0),
    size_breakdown JSONB NOT NULL DEFAULT '{}'::jsonb,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_inr NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (unit_price_inr >= 0),
    total_amount_inr NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (total_amount_inr >= 0),
    due_date DATE NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'pending' CHECK (
        status IN ('pending', 'in_production', 'completed', 'dispatched', 'cancelled')
    ),
    is_rush BOOLEAN NOT NULL DEFAULT FALSE,
    bill_number VARCHAR(64) NULL,
    cloned_from_order_id INTEGER NULL REFERENCES orders(id),
    client_event_id VARCHAR(64) NULL UNIQUE,
    created_by INTEGER NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_orders_customer_id ON orders (customer_id);
CREATE INDEX IF NOT EXISTS ix_orders_due_date ON orders (due_date);
CREATE INDEX IF NOT EXISTS ix_orders_status ON orders (status);

CREATE TABLE IF NOT EXISTS production_stages (
    id SERIAL PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    stage_name VARCHAR(20) NOT NULL CHECK (
        stage_name IN ('cutting', 'printing', 'stitching', 'finishing', 'packing')
    ),
    stage_order SMALLINT NOT NULL CHECK (stage_order BETWEEN 1 AND 5),
    target_qty INTEGER NOT NULL CHECK (target_qty > 0),
    completed_qty INTEGER NOT NULL DEFAULT 0 CHECK (completed_qty >= 0),
    status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'in_progress', 'done')),
    updated_by INTEGER NULL REFERENCES users(id),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_order_stage UNIQUE (order_id, stage_name)
);

CREATE INDEX IF NOT EXISTS ix_production_stages_order_id ON production_stages (order_id);

CREATE TABLE IF NOT EXISTS fabric_stock (
    id SERIAL PRIMARY KEY,
    fabric_type VARCHAR(80) NOT NULL,
    color VARCHAR(60) NOT NULL,
    gsm INTEGER NOT NULL CHECK (gsm > 0),
    available_kg NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (available_kg >= 0),
    consumed_kg NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (consumed_kg >= 0),
    scrap_kg NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (scrap_kg >= 0),
    reorder_threshold_kg NUMERIC(12, 2) NOT NULL DEFAULT 50 CHECK (reorder_threshold_kg >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS payments (
    id SERIAL PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    amount_inr NUMERIC(14, 2) NOT NULL CHECK (amount_inr > 0),
    payment_type VARCHAR(20) NOT NULL DEFAULT 'advance' CHECK (
        payment_type IN ('advance', 'partial', 'final')
    ),
    payment_mode VARCHAR(24) NOT NULL DEFAULT 'upi' CHECK (
        payment_mode IN ('cash', 'upi', 'bank_transfer', 'cheque')
    ),
    reference_note VARCHAR(200) NULL,
    paid_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    client_event_id VARCHAR(64) NULL UNIQUE,
    recorded_by INTEGER NOT NULL REFERENCES users(id)
);

CREATE INDEX IF NOT EXISTS ix_payments_order_id ON payments (order_id);
CREATE INDEX IF NOT EXISTS ix_payments_customer_id ON payments (customer_id);

CREATE TABLE IF NOT EXISTS sync_events (
    client_event_id VARCHAR(64) PRIMARY KEY,
    event_type VARCHAR(48) NOT NULL,
    entity_type VARCHAR(48) NOT NULL,
    entity_id INTEGER NULL,
    actor_user_id INTEGER NOT NULL REFERENCES users(id),
    response_payload JSONB NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    action VARCHAR(64) NOT NULL,
    entity_type VARCHAR(48) NOT NULL,
    entity_id INTEGER NULL,
    client_event_id VARCHAR(64) NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_audit_logs_entity ON audit_logs (entity_type, entity_id);
CREATE INDEX IF NOT EXISTS ix_audit_logs_created_at ON audit_logs (created_at);

CREATE TABLE IF NOT EXISTS agent_drafts (
    draft_id VARCHAR(64) PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    tool_name VARCHAR(64) NOT NULL,
    payload JSONB NOT NULL,
    summary_en TEXT NOT NULL,
    summary_ta TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_agent_drafts_user_id ON agent_drafts (user_id);
