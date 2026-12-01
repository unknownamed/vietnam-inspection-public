-- Root-reviewed private D1 fixed photo/semantic/result storage. Never store credentials.
CREATE TABLE jobs(
 id TEXT PRIMARY KEY, owner TEXT NOT NULL, created INTEGER NOT NULL,
 expires INTEGER NOT NULL, state TEXT NOT NULL,
 photo_sha TEXT NOT NULL, photo_bytes INTEGER NOT NULL CHECK(photo_bytes BETWEEN 1 AND 8388608),
 metadata TEXT NOT NULL CHECK(length(metadata)<=16384),
 confirmation TEXT, claim_nonce TEXT UNIQUE, claim_token TEXT, worker TEXT,
 cancel_requested INTEGER NOT NULL DEFAULT 0 CHECK(cancel_requested IN(0,1)),
 result_sha TEXT, closure TEXT CHECK(closure IS NULL OR length(closure)<=16384)
);
CREATE INDEX jobs_owner ON jobs(owner,created);
CREATE INDEX jobs_pending ON jobs(state,created);
CREATE TABLE slot(id INTEGER PRIMARY KEY CHECK(id=1),job TEXT);
INSERT INTO slot(id,job) VALUES(1,NULL);
CREATE TABLE daily(day TEXT PRIMARY KEY,uploads INTEGER NOT NULL CHECK(uploads BETWEEN 0 AND 64));

-- Only three internal object kinds. 8 MiB maximum, at most eight <=1 MiB rows.
CREATE TABLE objects(job TEXT NOT NULL,kind TEXT NOT NULL CHECK(kind IN('photo','semantic','result')),
 bytes INTEGER NOT NULL CHECK(bytes BETWEEN 1 AND 8388608),sha TEXT NOT NULL,
 chunks INTEGER NOT NULL CHECK(chunks BETWEEN 1 AND 8),PRIMARY KEY(job,kind));
CREATE TABLE object_chunks(job TEXT NOT NULL,kind TEXT NOT NULL,number INTEGER NOT NULL CHECK(number BETWEEN 0 AND 7),
 data BLOB NOT NULL CHECK(length(data) BETWEEN 1 AND 1048576),PRIMARY KEY(job,kind,number));
