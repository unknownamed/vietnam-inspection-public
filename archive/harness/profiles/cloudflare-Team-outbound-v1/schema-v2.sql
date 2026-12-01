-- Additive v2 migration; execute only after Root review over the existing v1 DB.
-- Existing jobs/slot/daily/objects/object_chunks are not created, altered or dropped.
CREATE TABLE IF NOT EXISTS report_revisions_v2(
 job TEXT NOT NULL,
 revision INTEGER NOT NULL CHECK(revision BETWEEN 1 AND 1000001),
 save_key TEXT NOT NULL,
 base_digest TEXT NOT NULL,
 analysis_digest TEXT NOT NULL,
 mapping_digest TEXT NOT NULL,
 confirmation_digest TEXT NOT NULL,
 roi_revision INTEGER NOT NULL CHECK(roi_revision>0),
 notes_digest TEXT NOT NULL,
 document TEXT NOT NULL CHECK(length(document)<=16384),
 created INTEGER NOT NULL,
 PRIMARY KEY(job,revision),UNIQUE(job,save_key)
);
