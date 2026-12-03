-- REVIEW AND APPLY MANUALLY. Never run against the live DB from tests/startup.
BEGIN;
SET LOCAL lock_timeout = '5s';
CREATE TABLE helpdesk.password_reset_token (
    digest char(64) PRIMARY KEY CHECK (digest ~ '^[0-9a-f]{64}$'),
    account_id bigint NOT NULL REFERENCES helpdesk.nguoi_dung(nd_ma),
    account_version text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    expires_at timestamptz NOT NULL,
    used_at timestamptz,
    CHECK (expires_at > created_at)
);
CREATE INDEX ix_password_reset_account ON helpdesk.password_reset_token(account_id,created_at DESC);
CREATE TABLE helpdesk.account_email_outbox (
    id uuid PRIMARY KEY,
    account_id bigint NOT NULL REFERENCES helpdesk.nguoi_dung(nd_ma),
    event text NOT NULL CHECK (event IN ('password_reset','password_changed')),
    reset_digest char(64) REFERENCES helpdesk.password_reset_token(digest),
    -- Encrypted transport envelope only, never a plaintext token/link. Cleared after delivery.
    encrypted_token bytea,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','sending','sent','failed','uncertain','cancelled')),
    attempts integer NOT NULL DEFAULT 0,
    next_attempt timestamptz NOT NULL DEFAULT clock_timestamp(),
    claimed_at timestamptz,
    CHECK ((event='password_reset' AND reset_digest IS NOT NULL) OR
           (event='password_changed' AND reset_digest IS NULL AND encrypted_token IS NULL))
);
CREATE INDEX ix_account_email_pending ON helpdesk.account_email_outbox(next_attempt) WHERE state='pending';
COMMIT;
