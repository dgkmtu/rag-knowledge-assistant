CREATE TABLE documents (
    document_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    category TEXT,
    document_type TEXT,
    active_version_id UUID,
    deleted_at TIMESTAMPTZ,
    created_by UUID NOT NULL REFERENCES users(user_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE document_versions (
    version_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES documents(document_id),
    version_no INTEGER NOT NULL CHECK (version_no >= 1),
    file_name TEXT NOT NULL,
    file_type TEXT NOT NULL CHECK (
        file_type IN ('txt', 'md')
    ),
    s3_key TEXT NOT NULL UNIQUE,
    file_size BIGINT NOT NULL CHECK (file_size > 0),
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (
        status IN ('PENDING', 'INDEXING', 'READY', 'FAILED')
    ),
    created_by UUID NOT NULL REFERENCES users(user_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (document_id, version_no),
    UNIQUE (document_id, version_id)
);

ALTER TABLE documents
ADD CONSTRAINT fk_documents_active_version
FOREIGN KEY (document_id, active_version_id)
REFERENCES document_versions(document_id, version_id);