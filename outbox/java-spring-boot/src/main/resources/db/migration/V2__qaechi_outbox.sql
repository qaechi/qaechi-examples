-- The qaechi outbox table, copied from db/qaechi-outbox/postgresql.sql in the qaechi-outbox jar.
-- A CDC relay reads it: aggregatetype is the topic, aggregateid the Kafka key, payload the job
-- message, traceparent a Kafka header.
CREATE TABLE IF NOT EXISTS qaechi_outbox (
  id            uuid         PRIMARY KEY,
  aggregatetype varchar(64)  NOT NULL,
  aggregateid   varchar(200) NOT NULL,
  type          varchar(64)  NOT NULL,
  payload       jsonb        NOT NULL,
  traceparent   varchar(55),
  created_at    timestamptz  NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS qaechi_outbox_created_at ON qaechi_outbox (created_at);
