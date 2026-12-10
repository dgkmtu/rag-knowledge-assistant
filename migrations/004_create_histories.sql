CREATE TABLE search_histories (
    search_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(user_id),
    query TEXT NOT NULL,
    search_type TEXT NOT NULL CHECK (
        search_type IN ('keyword', 'vector', 'hybrid')
    ),
    results JSONB NOT NULL,
    elapsed_ms INTEGER NOT NULL CHECK (elapsed_ms >= 0),
    embedding_model TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE generation_histories (
    generation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    search_id UUID NOT NULL REFERENCES search_histories(search_id),
    selected_versions JSONB NOT NULL,
    answer TEXT NOT NULL,
    "references" JSONB NOT NULL,
    missing_information JSONB NOT NULL,
    model TEXT NOT NULL,
    elapsed_ms INTEGER NOT NULL CHECK (elapsed_ms >= 0),
    feedback TEXT CHECK (
        feedback IN ('GOOD', 'BAD')
    ),
    feedback_updated_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_search_histories_user_id
ON search_histories (user_id);

CREATE INDEX idx_generation_histories_search_id
ON generation_histories (search_id);