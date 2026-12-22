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

CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name     TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('user', 'admin')),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Mã định danh nội bộ gửi trong OCPP (idTag); sinh từ id nên luôn duy nhất, ngắn hơn 20 ký tự.
    id_tag        TEXT GENERATED ALWAYS AS ('U' || id::text) STORED
);

-- Bảng users đã tạo từ trước chưa có cột id_tag: thêm vào (cột sinh tự điền cho người dùng cũ).
ALTER TABLE users ADD COLUMN IF NOT EXISTS id_tag TEXT GENERATED ALWAYS AS ('U' || id::text) STORED;
CREATE UNIQUE INDEX IF NOT EXISTS users_id_tag_key ON users (id_tag);

CREATE TABLE IF NOT EXISTS vehicles (
    id             SERIAL PRIMARY KEY,
    user_id        INT NOT NULL REFERENCES users (id),
    connector_type TEXT NOT NULL,
    max_power_kw   DOUBLE PRECISION NOT NULL CHECK (max_power_kw > 0),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- [TODO] Chuyển sang công cụ migration (Alembic) khi có nhiều thay đổi cấu trúc bảng.
ALTER TABLE charge_points ADD COLUMN IF NOT EXISTS latitude  DOUBLE PRECISION;
ALTER TABLE charge_points ADD COLUMN IF NOT EXISTS longitude DOUBLE PRECISION;
ALTER TABLE connectors ADD COLUMN IF NOT EXISTS connector_type TEXT;
ALTER TABLE connectors ADD COLUMN IF NOT EXISTS max_power_kw   DOUBLE PRECISION;

CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE IF NOT EXISTS reservations (
    id              SERIAL PRIMARY KEY,
    user_id         INT NOT NULL REFERENCES users (id),
    charge_point_id TEXT NOT NULL,
    connector_id    INT NOT NULL,
    starts_at       TIMESTAMPTZ NOT NULL,
    ends_at         TIMESTAMPTZ NOT NULL,
    status          TEXT NOT NULL DEFAULT 'held' CHECK (status IN ('held', 'used', 'cancelled', 'expired')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (charge_point_id, connector_id) REFERENCES connectors (charge_point_id, connector_id),
    CHECK (ends_at > starts_at),
    -- Lớp bảo vệ thứ hai ở cơ sở dữ liệu: một đầu sạc không có hai giữ chỗ chồng khung giờ.
    -- Tính cả 'used' (đang sạc) để đầu sạc đang bận không bị đặt chồng lên; 'cancelled' và 'expired' thì nhả chỗ.
    CONSTRAINT reservations_no_overlap EXCLUDE USING gist (
        charge_point_id WITH =, connector_id WITH =, tstzrange(starts_at, ends_at) WITH &&
    ) WHERE (status IN ('held', 'used'))
);

-- Bảng đã tạo từ trước có ràng buộc cũ (chỉ tính 'held', tên do Postgres tự đặt): thay bằng ràng buộc mới.
-- Chạy lặp an toàn: lần sau ràng buộc mới đã có nên không làm gì.
DO $$
BEGIN
    ALTER TABLE reservations DROP CONSTRAINT IF EXISTS reservations_charge_point_id_connector_id_tstzrange_excl;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'reservations_no_overlap') THEN
        ALTER TABLE reservations ADD CONSTRAINT reservations_no_overlap EXCLUDE USING gist (
            charge_point_id WITH =, connector_id WITH =, tstzrange(starts_at, ends_at) WITH &&
        ) WHERE (status IN ('held', 'used'));
    END IF;
END $$;

-- Sổ cái kép. Tiền là số nguyên đồng (VND), không dùng số thực để khỏi sai số.
-- Mỗi khoản ghi (ledger_transfers) có đúng hai dòng (ledger_entries): một dòng trừ ở tài khoản nguồn (ngân hàng),
-- một dòng cộng ở tài khoản đích (doanh thu). Không có ví hay số dư: người dùng trả thẳng qua ngân hàng mỗi lần.
DROP TABLE IF EXISTS wallets;  -- mô hình ví nạp tiền trả dần đã bỏ

CREATE TABLE IF NOT EXISTS ledger_transfers (
    id              BIGSERIAL PRIMARY KEY,
    kind            TEXT NOT NULL CONSTRAINT ledger_transfers_kind CHECK (kind IN ('charge', 'penalty')),
    -- Gửi lại cùng khóa thì không ghi lần nữa (chống ghi trùng khi ngân hàng báo lặp).
    idempotency_key TEXT NOT NULL UNIQUE,
    amount_vnd      BIGINT NOT NULL CHECK (amount_vnd > 0),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ledger_entries (
    id          BIGSERIAL PRIMARY KEY,
    transfer_id BIGINT NOT NULL REFERENCES ledger_transfers (id),
    account     TEXT NOT NULL,
    amount_vnd  BIGINT NOT NULL CHECK (amount_vnd <> 0)  -- âm: tiền ra khỏi tài khoản; dương: tiền vào
);
CREATE INDEX IF NOT EXISTS ledger_entries_transfer ON ledger_entries (transfer_id);

-- Bảng tạo từ lúc còn mô hình ví: bỏ cột user_id thừa và thay ràng buộc loại khoản ghi (không còn 'topup').
-- Chạy lặp an toàn: lần sau không còn gì để đổi.
ALTER TABLE ledger_entries DROP COLUMN IF EXISTS user_id;
DO $$
BEGIN
    ALTER TABLE ledger_transfers DROP CONSTRAINT IF EXISTS ledger_transfers_kind_check;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ledger_transfers_kind') THEN
        ALTER TABLE ledger_transfers ADD CONSTRAINT ledger_transfers_kind CHECK (kind IN ('charge', 'penalty'));
    END IF;
END $$;

-- Lớp bảo vệ thứ hai: lúc chốt giao dịch, tổng các dòng của mỗi lần chuyển tiền phải bằng 0 (tiền không tự sinh ra
-- hay mất đi). Kiểm tra hoãn đến cuối giao dịch để cho phép ghi từng dòng một.
CREATE OR REPLACE FUNCTION ledger_transfer_must_balance() RETURNS trigger AS $$
BEGIN
    IF (SELECT sum(amount_vnd) FROM ledger_entries WHERE transfer_id = NEW.transfer_id) <> 0 THEN
        RAISE EXCEPTION 'Sổ cái lệch: tổng các dòng của lần chuyển % khác 0', NEW.transfer_id
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS ledger_entries_balance ON ledger_entries;
CREATE CONSTRAINT TRIGGER ledger_entries_balance
    AFTER INSERT ON ledger_entries
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION ledger_transfer_must_balance();

-- Đơn thanh toán: một khoản người dùng phải trả (phí sạc hoặc tiền phạt) bằng cách quét QR trả thẳng qua ngân hàng.
-- source_key nói đơn sinh ra từ đâu (ví dụ 'reservation:12'); UNIQUE để sự kiện gửi lặp không tạo đơn đôi.
-- reference là nội dung chuyển khoản, sinh từ id (giống id_tag của users), ngân hàng báo về theo mã này.
CREATE TABLE IF NOT EXISTS payment_orders (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users (id),
    kind       TEXT NOT NULL CHECK (kind IN ('charge', 'penalty')),
    amount_vnd BIGINT NOT NULL CHECK (amount_vnd > 0),
    source_key TEXT NOT NULL UNIQUE,
    status     TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'paid', 'expired')),
    expires_at TIMESTAMPTZ NOT NULL,
    reference  TEXT GENERATED ALWAYS AS ('EV' || id::text) STORED UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS payment_orders_user ON payment_orders (user_id);
