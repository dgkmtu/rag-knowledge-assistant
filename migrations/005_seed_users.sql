INSERT INTO users (user_id, name, role)
VALUES
    (
        '00000000-0000-0000-0000-000000000001',
        'Operator',
        'OPERATOR'
    ),
    (
        '00000000-0000-0000-0000-000000000002',
        'Administrator',
        'ADMIN'
    )
ON CONFLICT (user_id) DO NOTHING;