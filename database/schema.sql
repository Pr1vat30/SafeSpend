-- SafeSpend database schema (source of truth; see the SDD data dictionary).
-- Applied by the db-init job on every `docker compose up`, so it must be idempotent and must never
-- delete data: use CREATE ... IF NOT EXISTS, never DROP. Changing an existing table needs an ALTER
-- statement, or a reset of the local database (README, "Data persistence").

BEGIN;

CREATE TABLE IF NOT EXISTS _user (
                       id_user BIGINT GENERATED ALWAYS AS IDENTITY,
                       name VARCHAR(100) NOT NULL,
                       surname VARCHAR(100) NOT NULL,
                       email VARCHAR(254) NOT NULL UNIQUE,
                       password TEXT NOT NULL,
                       privacy_accepted_at TIMESTAMPTZ NOT NULL,
                       disclaimer_accepted_at TIMESTAMPTZ NOT NULL,
                       failed_login_attempts INTEGER NOT NULL DEFAULT 0,
                       locked_until TIMESTAMPTZ,
                       tokens_valid_after TIMESTAMPTZ,
                       created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

                       CONSTRAINT pk_user PRIMARY KEY (id_user),
                       CONSTRAINT chk_user_name CHECK (btrim(name) <> ''),
                       CONSTRAINT chk_user_surname CHECK (btrim(surname) <> ''),
                       CONSTRAINT chk_user_email CHECK (btrim(email) <> ''),
                       CONSTRAINT chk_user_failed_attempts CHECK (failed_login_attempts >= 0)
);

CREATE TABLE IF NOT EXISTS financial_profile (
                                   id_user BIGINT,
                                   safety_buffer NUMERIC(12,2) NOT NULL DEFAULT 0,
                                   horizon_days INTEGER NOT NULL DEFAULT 30,
                                   estimated_variable_expenses NUMERIC(12,2),
                                   ai_consent BOOLEAN NOT NULL DEFAULT FALSE,
                                   updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

                                   CONSTRAINT pk_financial_profile PRIMARY KEY (id_user),
                                   CONSTRAINT fk_profile_user FOREIGN KEY (id_user) REFERENCES _user ON DELETE CASCADE,
                                   CONSTRAINT chk_profile_safety_buffer CHECK (safety_buffer >= 0 AND safety_buffer <> 'NaN'::numeric),
                                   CONSTRAINT chk_profile_horizon CHECK (horizon_days IN (30, 60, 90)),
                                   CONSTRAINT chk_profile_variable_exp CHECK (
                                       estimated_variable_expenses >= 0 AND estimated_variable_expenses <> 'NaN'::numeric
                                       )
);

CREATE TABLE IF NOT EXISTS category (
                          id_category BIGINT GENERATED ALWAYS AS IDENTITY,
                          id_user BIGINT,
                          name VARCHAR(100) NOT NULL,
                          type VARCHAR(10) NOT NULL DEFAULT 'expense',
                          is_default BOOLEAN NOT NULL DEFAULT FALSE,
                          created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

                          CONSTRAINT pk_category PRIMARY KEY (id_category),
                          CONSTRAINT fk_category_user FOREIGN KEY (id_user) REFERENCES _user ON DELETE CASCADE,
                          CONSTRAINT chk_category_name CHECK (btrim(name) <> ''),
                          CONSTRAINT chk_category_type CHECK (type IN ('income', 'expense', 'both')),
                          CONSTRAINT chk_category_system_user CHECK (is_default = (id_user IS NULL))
);

CREATE TABLE IF NOT EXISTS goal (
                      id_goal BIGINT GENERATED ALWAYS AS IDENTITY,
                      id_user BIGINT NOT NULL,
                      name VARCHAR(100) NOT NULL,
                      target_amount NUMERIC(12,2) NOT NULL,
                      deadline DATE NOT NULL,
                      installment_frequency VARCHAR(10) NOT NULL,
                      installment_amount NUMERIC(12,2) NOT NULL,
                      status VARCHAR(20) NOT NULL DEFAULT 'active',
                      created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

                      CONSTRAINT pk_goal PRIMARY KEY (id_goal),
                      CONSTRAINT fk_goal_user FOREIGN KEY (id_user) REFERENCES _user ON DELETE CASCADE,
                      CONSTRAINT chk_goal_name CHECK (btrim(name) <> ''),
                      CONSTRAINT chk_goal_target_amount CHECK (target_amount > 0 AND target_amount <> 'NaN'::numeric),
                      CONSTRAINT chk_goal_installment_amount CHECK (installment_amount > 0 AND installment_amount <= target_amount),
                      CONSTRAINT chk_goal_installment_frequency CHECK (installment_frequency IN ('weekly', 'monthly')),
                      CONSTRAINT chk_goal_status CHECK (status IN ('active', 'completed', 'suspended', 'expired'))
);

CREATE TABLE IF NOT EXISTS recurring_rule (
                                id_recurring_rule BIGINT GENERATED ALWAYS AS IDENTITY,
                                id_user BIGINT NOT NULL,
                                id_category BIGINT NOT NULL,
                                id_goal BIGINT,
                                name VARCHAR(100) NOT NULL,
                                type VARCHAR(10) NOT NULL,
                                amount NUMERIC(12,2) NOT NULL,
                                frequency VARCHAR(10) NOT NULL,
                                first_occurrence_date DATE NOT NULL,
                                end_date DATE,
                                last_processed_occurrence_date DATE,
                                is_installment BOOLEAN NOT NULL DEFAULT FALSE,
                                status VARCHAR(20) NOT NULL DEFAULT 'active',
                                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

                                CONSTRAINT pk_recurring_rule PRIMARY KEY (id_recurring_rule),
                                CONSTRAINT fk_rule_user FOREIGN KEY (id_user) REFERENCES _user ON DELETE CASCADE,
                                CONSTRAINT fk_rule_category FOREIGN KEY (id_category) REFERENCES category,
                                CONSTRAINT fk_rule_goal FOREIGN KEY (id_goal) REFERENCES goal ON DELETE SET NULL,
                                CONSTRAINT uq_rule_goal UNIQUE (id_goal),
                                CONSTRAINT chk_rule_name CHECK (btrim(name) <> ''),
                                CONSTRAINT chk_rule_type CHECK (type IN ('income', 'expense', 'saving')),
                                CONSTRAINT chk_rule_amount CHECK (amount > 0 AND amount <> 'NaN'::numeric),
                                CONSTRAINT chk_rule_frequency CHECK (frequency IN ('weekly', 'monthly', 'yearly')),
                                CONSTRAINT chk_rule_dates CHECK (end_date IS NULL OR first_occurrence_date <= end_date),
                                CONSTRAINT chk_rule_status CHECK (status IN ('active', 'suspended', 'terminated')),
                                CONSTRAINT chk_rule_installment CHECK (
                                    NOT is_installment OR (type = 'expense' AND frequency = 'monthly' AND end_date IS NOT NULL AND id_goal IS NULL)
                                    )
);

CREATE TABLE IF NOT EXISTS planned_transaction (
                                     id_planned_transaction BIGINT GENERATED ALWAYS AS IDENTITY,
                                     id_user BIGINT NOT NULL,
                                     id_category BIGINT NOT NULL,
                                     name VARCHAR(140) NOT NULL,
                                     type VARCHAR(10) NOT NULL,
                                     amount NUMERIC(12,2) NOT NULL,
                                     planned_date DATE NOT NULL,
                                     description VARCHAR(140),
                                     origin VARCHAR(25) NOT NULL DEFAULT 'manual',
                                     status VARCHAR(25) NOT NULL DEFAULT 'planned',
                                     created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

                                     CONSTRAINT pk_planned_transaction PRIMARY KEY (id_planned_transaction),
                                     CONSTRAINT fk_planned_user FOREIGN KEY (id_user) REFERENCES _user ON DELETE CASCADE,
                                     CONSTRAINT fk_planned_category FOREIGN KEY (id_category) REFERENCES category,
                                     CONSTRAINT chk_planned_name CHECK (btrim(name) <> ''),
                                     CONSTRAINT chk_planned_type CHECK (type IN ('income', 'expense')),
                                     CONSTRAINT chk_planned_amount CHECK (amount > 0 AND amount <> 'NaN'::numeric),
                                     CONSTRAINT chk_planned_origin CHECK (origin IN ('manual', 'alternative_simulator')),
                                     CONSTRAINT chk_planned_status CHECK (status IN ('planned', 'pending_confirmation', 'recorded', 'cancelled')),
                                     CONSTRAINT chk_planned_pending_income CHECK (status <> 'pending_confirmation' OR type = 'income')
);

CREATE TABLE IF NOT EXISTS transaction (
                             id_transaction BIGINT GENERATED ALWAYS AS IDENTITY,
                             id_user BIGINT NOT NULL,
                             id_category BIGINT,
                             id_recurring_rule BIGINT,
                             id_planned_transaction BIGINT,
                             description VARCHAR(140),
                             type VARCHAR(15) NOT NULL,
                             amount NUMERIC(12,2) NOT NULL,
                             transaction_date DATE NOT NULL,
                             occurrence_date DATE,
                             origin VARCHAR(20) NOT NULL DEFAULT 'manual',
                             created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

                             CONSTRAINT pk_transaction PRIMARY KEY (id_transaction),
                             CONSTRAINT fk_transaction_user FOREIGN KEY (id_user) REFERENCES _user ON DELETE CASCADE,
                             CONSTRAINT fk_transaction_category FOREIGN KEY (id_category) REFERENCES category,
                             CONSTRAINT fk_transaction_rule FOREIGN KEY (id_recurring_rule) REFERENCES recurring_rule ON DELETE SET NULL,
                             CONSTRAINT fk_transaction_planned FOREIGN KEY (id_planned_transaction) REFERENCES planned_transaction ON DELETE SET NULL,
                             CONSTRAINT chk_transaction_type CHECK (type IN ('income', 'expense', 'adjustment')),
                             CONSTRAINT chk_transaction_amount CHECK (
                                 amount <> 'NaN'::numeric AND
                                 ((type = 'adjustment' AND amount <> 0) OR (type IN ('income', 'expense') AND amount > 0))
                                 ),
                             CONSTRAINT chk_transaction_origin CHECK (origin IN ('manual', 'ocr', 'recurring', 'planned', 'reconciliation')),
                             CONSTRAINT chk_transaction_category CHECK (type = 'adjustment' OR id_category IS NOT NULL),
                             CONSTRAINT chk_transaction_adjustment CHECK ((type = 'adjustment') = (origin = 'reconciliation')),
                             CONSTRAINT chk_transaction_occurrence CHECK ((origin = 'recurring') = (occurrence_date IS NOT NULL)),
                             CONSTRAINT chk_transaction_rule_origin CHECK (id_recurring_rule IS NULL OR origin = 'recurring'),
                             CONSTRAINT chk_transaction_planned_origin CHECK (id_planned_transaction IS NULL OR origin = 'planned'),
                             CONSTRAINT uq_rule_occurrence UNIQUE (id_recurring_rule, occurrence_date),
                             CONSTRAINT uq_transaction_planned UNIQUE (id_planned_transaction)
);

CREATE TABLE IF NOT EXISTS balance_snapshot (
                                  id_snapshot BIGINT GENERATED ALWAYS AS IDENTITY,
                                  id_user BIGINT NOT NULL,
                                  id_adjustment_transaction BIGINT,
                                  real_balance NUMERIC(12,2) NOT NULL,
                                  calculated_balance NUMERIC(12,2) NOT NULL,
                                  reconciliation_date DATE NOT NULL DEFAULT CURRENT_DATE,
                                  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

                                  CONSTRAINT pk_balance_snapshot PRIMARY KEY (id_snapshot),
                                  CONSTRAINT fk_snapshot_user FOREIGN KEY (id_user) REFERENCES _user ON DELETE CASCADE,
                                  CONSTRAINT fk_snapshot_transaction FOREIGN KEY (id_adjustment_transaction) REFERENCES "transaction" ON DELETE SET NULL,
                                  CONSTRAINT chk_snapshot_real_balance CHECK (real_balance <> 'NaN'::numeric),
                                  CONSTRAINT chk_snapshot_calc_balance CHECK (calculated_balance <> 'NaN'::numeric)
);

CREATE TABLE IF NOT EXISTS alert (
                       id_alert BIGINT GENERATED ALWAYS AS IDENTITY,
                       id_user BIGINT NOT NULL,
                       type VARCHAR(25) NOT NULL,
                       message TEXT NOT NULL,
                       trigger_date DATE NOT NULL DEFAULT CURRENT_DATE,
                       status VARCHAR(15) NOT NULL DEFAULT 'active',
                       created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                       resolved_at TIMESTAMPTZ,

                       CONSTRAINT pk_alert PRIMARY KEY (id_alert),
                       CONSTRAINT fk_alert_user FOREIGN KEY (id_user) REFERENCES _user ON DELETE CASCADE,
                       CONSTRAINT chk_alert_type CHECK (type IN ('risk_level', 'impending_expense', 'sts_drop')),
                       CONSTRAINT chk_alert_status CHECK (status IN ('active', 'read', 'resolved')),
                       CONSTRAINT chk_alert_message CHECK (btrim(message) <> ''),
                       CONSTRAINT chk_alert_resolution CHECK ((status = 'resolved') = (resolved_at IS NOT NULL))
);

-- Daily STS of the last days, used only to detect a drop of more than 30% compared with the
-- previous day (RF_CG_3, condition c). Written by the alert checks, kept for one week.
CREATE TABLE IF NOT EXISTS daily_sts (
                           id_user BIGINT NOT NULL,
                           sts_date DATE NOT NULL,
                           daily_sts NUMERIC(12,2) NOT NULL,

                           CONSTRAINT pk_daily_sts PRIMARY KEY (id_user, sts_date),
                           CONSTRAINT fk_daily_sts_user FOREIGN KEY (id_user) REFERENCES _user ON DELETE CASCADE,
                           CONSTRAINT chk_daily_sts_value CHECK (daily_sts >= 0 AND daily_sts <> 'NaN'::numeric)
);

CREATE TABLE IF NOT EXISTS achievement (
                             id_achievement BIGINT GENERATED ALWAYS AS IDENTITY,
                             name VARCHAR(100) NOT NULL,
                             description TEXT NOT NULL,
                             badge_path TEXT NOT NULL,
                             criterion JSONB NOT NULL,

                             CONSTRAINT pk_achievement PRIMARY KEY (id_achievement),
                             CONSTRAINT chk_achievement_name CHECK (btrim(name) <> ''),
                             CONSTRAINT chk_achievement_description CHECK (btrim(description) <> ''),
                             CONSTRAINT chk_achievement_badge_path CHECK (btrim(badge_path) <> ''),
                             CONSTRAINT chk_achievement_criterion CHECK (
                                 jsonb_typeof(criterion) = 'object'
                                     AND criterion ? 'type'
                                     AND jsonb_typeof(criterion -> 'type') = 'string'
                                     AND btrim(criterion ->> 'type') <> ''
                                 )
);

CREATE TABLE IF NOT EXISTS user_achievement (
                                  id_user BIGINT NOT NULL,
                                  id_achievement BIGINT NOT NULL,
                                  unlocked_at TIMESTAMPTZ NOT NULL DEFAULT now(),

                                  CONSTRAINT pk_user_achievement PRIMARY KEY (id_user, id_achievement),
                                  CONSTRAINT fk_user_achievement_user FOREIGN KEY (id_user) REFERENCES _user ON DELETE CASCADE,
                                  CONSTRAINT fk_user_achievement_achievement FOREIGN KEY (id_achievement) REFERENCES achievement ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_transaction_user_date ON "transaction" (id_user, transaction_date DESC);
CREATE INDEX IF NOT EXISTS idx_recurring_user_status ON recurring_rule (id_user, status);
CREATE INDEX IF NOT EXISTS idx_planned_user_date ON planned_transaction (id_user, planned_date, status);
CREATE INDEX IF NOT EXISTS idx_alert_user_status ON alert (id_user, status);
CREATE UNIQUE INDEX IF NOT EXISTS uq_alert_user_type_open ON alert (id_user, type)
    WHERE status IN ('active', 'read');
CREATE INDEX IF NOT EXISTS idx_snapshot_user_date ON balance_snapshot (id_user, reconciliation_date DESC);

-- One adjustment transaction belongs to at most one snapshot.
CREATE UNIQUE INDEX IF NOT EXISTS uq_snapshot_adjustment_transaction ON balance_snapshot (id_adjustment_transaction);

-- Columns added after the first release. CREATE TABLE IF NOT EXISTS skips existing tables,
-- so these ALTER statements bring an existing database up to date without losing data.
-- tokens_valid_after: tokens issued (claim iat) before this instant are rejected (logout, RNF_SE_1).
ALTER TABLE _user ADD COLUMN IF NOT EXISTS tokens_valid_after TIMESTAMPTZ;

-- Default categories (B-06, RF_TRA): shared by every user (id_user IS NULL, is_default = TRUE).
-- Idempotent: a row is inserted only when it does not exist yet, so re-applying never duplicates it.
INSERT INTO category (id_user, name, type, is_default)
SELECT NULL, v.name, v.type, TRUE
FROM (VALUES
          ('Alimentari', 'expense'),
          ('Casa', 'expense'),
          ('Trasporti', 'expense'),
          ('Salute', 'expense'),
          ('Abbigliamento', 'expense'),
          ('Svago', 'expense'),
          ('Altro', 'expense'),
          ('Stipendio', 'income'),
          ('Altro', 'income')
     ) AS v(name, type)
WHERE NOT EXISTS (
    SELECT 1 FROM category c WHERE c.id_user IS NULL AND c.name = v.name AND c.type = v.type
);

-- Achievement catalog (RF_PRE_6): the fixed rules checked every day by the Scheduler.
-- criterion.type selects the check in AchievementService, criterion.target is the threshold.
-- Idempotent like the categories: a row is inserted only when its name does not exist yet.
INSERT INTO achievement (name, description, badge_path, criterion)
SELECT v.name, v.description, v.badge_path, v.criterion::jsonb
FROM (VALUES
          ('Buffer intatto',
           'Saldo reale mai sotto il Safety Buffer negli ultimi 30 giorni',
           '/badges/buffer-intatto.svg',
           '{"type": "buffer_intact_30d", "target": 30}'),
          ('Saldo allineato',
           'Almeno una riconciliazione a settimana per 4 settimane consecutive',
           '/badges/saldo-allineato.svg',
           '{"type": "reconciled_4_weeks", "target": 4}')
     ) AS v(name, description, badge_path, criterion)
WHERE NOT EXISTS (SELECT 1 FROM achievement a WHERE a.name = v.name);

COMMIT;
