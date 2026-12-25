import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture
def job_id():
    """A temporary jobs row for DB tests; removed afterwards. Skips if the migration is missing."""
    from app.db import get_connection

    conn = get_connection()
    if conn.execute("SELECT to_regclass('public.job_cards')").fetchone()[0] is None:
        conn.close()
        pytest.skip("apply backend/db/migrations/002_cards.sql first")
    conn.execute("DELETE FROM jobs WHERE source_url = %s", ("test://cards/1",))
    jid = conn.execute(
        "INSERT INTO jobs (source_url, title, description, content_hash) "
        "VALUES (%s, %s, %s, %s) RETURNING id",
        ("test://cards/1", "Test job", "d", "h")).fetchone()[0]
    try:
        yield jid
    finally:
        conn.execute("DELETE FROM jobs WHERE id = %s", (jid,))
        conn.close()