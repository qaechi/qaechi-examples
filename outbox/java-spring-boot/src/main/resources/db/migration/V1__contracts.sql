CREATE TABLE contracts (
  id           varchar(64)  PRIMARY KEY,
  contract_no  varchar(64)  NOT NULL UNIQUE,
  title        varchar(200) NOT NULL,
  storage_path varchar(500) NOT NULL,
  parse_job_id varchar(80),
  status       varchar(20)  NOT NULL,
  result_id    varchar(200),
  created_at   timestamptz  NOT NULL DEFAULT now()
);
CREATE INDEX contracts_parse_job_id ON contracts (parse_job_id);
