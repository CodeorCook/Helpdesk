-- Manual rollback ONLY after disabling recovery endpoints/worker and reviewing queued mail.
-- Removes recovery tokens/security mail queue, never accounts, passwords, tickets or history.
BEGIN;
SET LOCAL lock_timeout = '5s';
DROP TABLE helpdesk.account_email_outbox;
DROP TABLE helpdesk.password_reset_token;
COMMIT;
