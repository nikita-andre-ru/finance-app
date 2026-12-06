-- ============================================
-- FINANCE APP - Supabase Schema Setup
-- Выполни этот скрипт в Supabase SQL Editor
-- ============================================

-- 1. Таблица транзакций (отдельно от fin_docs)
CREATE TABLE IF NOT EXISTS fin_transactions (
  id TEXT PRIMARY KEY,
  data JSONB NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  deleted_at TIMESTAMPTZ DEFAULT NULL,  -- soft delete
  version INTEGER DEFAULT 1
);

-- Индексы для быстрого поиска
CREATE INDEX IF NOT EXISTS fin_tx_date ON fin_transactions ((data->>'date'));
CREATE INDEX IF NOT EXISTS fin_tx_account ON fin_transactions ((data->>'accountId'));
CREATE INDEX IF NOT EXISTS fin_tx_deleted ON fin_transactions (deleted_at) WHERE deleted_at IS NULL;

-- 2. Таблица версий транзакций (история изменений)
CREATE TABLE IF NOT EXISTS fin_transaction_versions (
  id BIGSERIAL PRIMARY KEY,
  transaction_id TEXT NOT NULL,
  version INTEGER NOT NULL,
  data JSONB NOT NULL,
  changed_at TIMESTAMPTZ DEFAULT NOW(),
  action TEXT NOT NULL  -- 'create', 'update', 'delete', 'restore'
);

CREATE INDEX IF NOT EXISTS fin_txv_tx_id ON fin_transaction_versions (transaction_id);

-- 3. Audit log (все изменения всех данных)
CREATE TABLE IF NOT EXISTS fin_audit (
  id BIGSERIAL PRIMARY KEY,
  tbl TEXT NOT NULL,          -- 'accounts', 'assets', 'transactions' и т.д.
  record_id TEXT NOT NULL,
  action TEXT NOT NULL,       -- 'create', 'update', 'delete', 'restore'
  old_data JSONB,
  new_data JSONB,
  ts TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS fin_audit_ts ON fin_audit (ts DESC);
CREATE INDEX IF NOT EXISTS fin_audit_record ON fin_audit (tbl, record_id);

-- 4. Снапшоты (ежедневный бэкап всех данных)
CREATE TABLE IF NOT EXISTS fin_snapshots (
  id BIGSERIAL PRIMARY KEY,
  snapshot_date DATE NOT NULL,
  data JSONB NOT NULL,        -- весь стейт приложения
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS fin_snap_date ON fin_snapshots (snapshot_date DESC);

-- 5. Включаем Realtime для нужных таблиц
-- (нужно также включить в Supabase Dashboard → Database → Replication)
ALTER PUBLICATION supabase_realtime ADD TABLE fin_transactions;
ALTER PUBLICATION supabase_realtime ADD TABLE fin_docs;

-- 6. Автообновление updated_at для транзакций
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER fin_transactions_updated_at
  BEFORE UPDATE ON fin_transactions
  FOR EACH ROW EXECUTE FUNCTION update_updated_at();

-- 7. Миграция: переносим транзакции из fin_docs в fin_transactions
-- ВНИМАНИЕ: выполни только после проверки!
-- INSERT INTO fin_transactions (id, data, created_at)
-- SELECT id, data, NOW()
-- FROM fin_docs
-- WHERE col = 'transactions'
-- ON CONFLICT (id) DO NOTHING;

SELECT 'Setup complete! Таблицы созданы.' as status;
