"""An append-only event ledger. Revisions come from the source quote line."""

import sqlite3
from contextlib import closing
from pathlib import Path

from .domain import Answer, Event, Scope, Term

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    tenant TEXT NOT NULL, quote TEXT NOT NULL, line TEXT NOT NULL,
    revision INTEGER NOT NULL, thread TEXT NOT NULL, term TEXT NOT NULL,
    action TEXT NOT NULL, value INTEGER,
    PRIMARY KEY (tenant, quote, line, term, revision)
) WITHOUT ROWID
"""


def ingest(db: Path, events: list[Event]) -> int:
    inserted = 0
    with closing(sqlite3.connect(db, timeout=15)) as conn, conn:
        conn.execute(SCHEMA)
        for event in events:
            key = (event.tenant, event.quote, event.line, event.term, event.revision)
            fact = (event.thread, event.action, event.value)
            cursor = conn.execute(
                """INSERT INTO events (tenant, quote, line, term, revision, thread, action, value)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT (tenant, quote, line, term, revision) DO NOTHING""",
                key + fact,
            )
            if cursor.rowcount:
                inserted += 1
            else:
                existing = conn.execute(
                    """SELECT thread, action, value FROM events
                       WHERE tenant=? AND quote=? AND line=? AND term=? AND revision=?""",
                    key,
                ).fetchone()
                if existing != fact:
                    raise ValueError(
                        f"Conflicting event at {'/'.join(key[:4])} revision {event.revision}"
                    )
    return inserted


def recall(db: Path, scope: Scope, term: Term, *, include_proposals: bool = False) -> Answer:
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        row = conn.execute(
            """SELECT action, value, revision, thread FROM events
               WHERE tenant=? AND quote=? AND line=? AND revision<=? AND term=?
                 AND (action != 'proposed' OR ?)
               ORDER BY revision DESC LIMIT 1""",
            (scope.tenant, scope.quote, scope.line, scope.at, term, include_proposals),
        ).fetchone()
    if row is None:
        return Answer(status="no_confirmation", term=term)
    return Answer(status=row[0], term=term, value=row[1], revision=row[2], thread=row[3])
