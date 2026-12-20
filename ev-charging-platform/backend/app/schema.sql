CREATE TABLE IF NOT EXISTS charge_points (
    id            TEXT PRIMARY KEY,
    auth_key_hash TEXT NOT NULL,
    vendor        TEXT,
    model         TEXT,
    connection    TEXT NOT NULL DEFAULT 'offline' CHECK (connection IN ('online', 'offline')),
    last_seen     TIMESTAMPTZ,
    registered_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS connectors (
    charge_point_id TEXT NOT NULL REFERENCES charge_points (id),
    connector_id    INT NOT NULL,
    status          TEXT NOT NULL,
    error_code      TEXT NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (charge_point_id, connector_id)
);

CREATE EXTENSION IF NOT EXISTS timescaledb;

CREATE TABLE IF NOT EXISTS charging_sessions (
    transaction_id  SERIAL PRIMARY KEY,
    charge_point_id TEXT NOT NULL REFERENCES charge_points (id),
    connector_id    INT NOT NULL,
    id_tag          TEXT NOT NULL,
    meter_start     INT NOT NULL,
    started_at      TIMESTAMPTZ NOT NULL,
    meter_stop      INT,
    stopped_at      TIMESTAMPTZ,
    stop_reason     TEXT
);

CREATE TABLE IF NOT EXISTS meter_values (
    time            TIMESTAMPTZ NOT NULL,
    charge_point_id TEXT NOT NULL,
    connector_id    INT NOT NULL,
    transaction_id  INT,
    measurand       TEXT NOT NULL,
    value           DOUBLE PRECISION NOT NULL,
    unit            TEXT NOT NULL
);

SELECT create_hypertable('meter_values', 'time', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS meter_values_cp_time ON meter_values (charge_point_id, time DESC);
