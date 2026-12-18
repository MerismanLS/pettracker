CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY DEFAULT gen_random_uuid()::text,
    pet_name VARCHAR(100) NOT NULL DEFAULT 'Питомец',
    type VARCHAR(20) NOT NULL CHECK (type IN ('feeding', 'walk', 'vet')),
    event_at TIMESTAMPTZ NOT NULL,
    comment VARCHAR(500) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DO $$
DECLARE
    old_check RECORD;
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'events' AND column_name = 'event_type'
    ) THEN
        ALTER TABLE events RENAME COLUMN event_type TO type;
        ALTER TABLE events RENAME COLUMN event_time TO event_at;

        FOR old_check IN
            SELECT conname FROM pg_constraint
            WHERE conrelid = 'events'::regclass AND contype = 'c'
        LOOP
            EXECUTE format('ALTER TABLE events DROP CONSTRAINT %I', old_check.conname);
        END LOOP;

        UPDATE events
        SET type = CASE type
            WHEN 'кормление' THEN 'feeding'
            WHEN 'прогулка' THEN 'walk'
            WHEN 'визит к ветеринару' THEN 'vet'
            ELSE type
        END;

        ALTER TABLE events ALTER COLUMN id DROP DEFAULT;
        ALTER TABLE events ALTER COLUMN id TYPE TEXT USING id::text;
        ALTER TABLE events ALTER COLUMN id SET DEFAULT gen_random_uuid()::text;
        ALTER TABLE events ALTER COLUMN pet_name SET DEFAULT 'Питомец';
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'events'::regclass AND conname = 'events_type_check'
    ) THEN
        ALTER TABLE events
        ADD CONSTRAINT events_type_check CHECK (type IN ('feeding', 'walk', 'vet'));
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_events_event_at ON events (event_at);
CREATE INDEX IF NOT EXISTS idx_events_type_event_at ON events (type, event_at);
