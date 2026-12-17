ALTER TABLE generation_histories
ADD COLUMN warnings JSONB NOT NULL DEFAULT '[]'::jsonb;
