-- Review and apply manually. Never execute automatically against DB_HELPDESK.
BEGIN;
SET LOCAL lock_timeout = '5s';
CREATE TABLE helpdesk.internal_message_read (
    user_id bigint NOT NULL REFERENCES helpdesk.nguoi_dung(nd_ma),
    message_id bigint NOT NULL REFERENCES helpdesk.tin_nhan(tn_ma),
    read_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (user_id, message_id)
);
-- Supports receipt lookups without changing messages or their contents.
CREATE INDEX ix_internal_read_message ON helpdesk.internal_message_read(message_id);
COMMIT;
