CREATE TABLE IF NOT EXISTS label_aliases(
    work TEXT NOT NULL,
    work_revision INTEGER NOT NULL,
    section TEXT NOT NULL,
    canonical TEXT NOT NULL,
    alias TEXT NOT NULL,
    alias_key TEXT NOT NULL,
    canonical_key TEXT NOT NULL,
    authority_ref TEXT NOT NULL,
    recorded_at INTEGER NOT NULL,
    PRIMARY KEY(work,work_revision,alias_key,canonical_key),
    FOREIGN KEY(work,work_revision) REFERENCES work_editions(work,revision)
);
CREATE UNIQUE INDEX IF NOT EXISTS label_alias_authority ON label_aliases(authority_ref);
