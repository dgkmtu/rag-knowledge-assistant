CREATE TABLE users (
    user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (
        role IN ('OPERATOR', 'ADMIN')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);