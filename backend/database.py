
import sqlite3
import json

from pathlib import Path
from contextlib import closing


DB_PATH = Path(__file__).resolve().parent / "timemachine.db"


# ========================================
# DATABASE CONNECTION
# ========================================

def get_connection():

    conn = sqlite3.connect(
        DB_PATH,
        timeout=10.0
    )

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA busy_timeout = 10000")

    return conn


# ========================================
# INITIALIZE REQUEST DATABASE
# ========================================

def init_db():

    with closing(get_connection()) as conn:

        # Enable Write-Ahead Logging

        conn.execute("PRAGMA journal_mode = WAL")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS requests (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                timestamp TEXT NOT NULL,

                method TEXT NOT NULL,

                path TEXT NOT NULL,

                query_string TEXT,

                request_content_type TEXT,

                request_body TEXT,

                response_content_type TEXT,

                response_body TEXT,

                status_code INTEGER,

                latency REAL

            )
        """)

        conn.commit()


# ========================================
# SAVE API REQUEST
# ========================================

def save_request(record):

    with closing(get_connection()) as conn:

        cursor = conn.execute("""
            INSERT INTO requests (

                timestamp,
                method,
                path,
                query_string,
                request_content_type,
                request_body,
                response_content_type,
                response_body,
                status_code,
                latency

            )

            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

        """, (

            record["timestamp"],
            record["method"],
            record["path"],
            record["query_string"],
            record["request_content_type"],
            record["request_body"],
            record["response_content_type"],
            record["response_body"],
            record["status_code"],
            record["latency"]

        ))

        conn.commit()

        return cursor.lastrowid


# ========================================
# FETCH REQUEST HISTORY
# ========================================

def get_all_requests():

    with closing(get_connection()) as conn:

        rows = conn.execute("""
            SELECT *
            FROM requests
            ORDER BY id DESC
            LIMIT 100
        """).fetchall()

        return [dict(row) for row in rows]


# ========================================
# FETCH INDIVIDUAL REQUEST
# ========================================

def get_request_by_id(request_id):

    with closing(get_connection()) as conn:

        row = conn.execute("""
            SELECT *
            FROM requests
            WHERE id = ?
        """, (request_id,)).fetchone()

        return dict(row) if row else None


# ========================================
# INITIALIZE REPLAY DATABASE
# ========================================

def init_replay_db():

    with closing(get_connection()) as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS replays (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                original_request_id INTEGER NOT NULL,

                timestamp TEXT NOT NULL,

                report_json TEXT NOT NULL

            )
        """)

        conn.commit()


# ========================================
# SAVE REPLAY REPORT
# ========================================

def save_replay(report):

    with closing(get_connection()) as conn:

        cursor = conn.execute("""
            INSERT INTO replays (

                original_request_id,
                timestamp,
                report_json

            )

            VALUES (?, ?, ?)

        """, (

            report["original"]["id"],

            report["replayed"]["timestamp"],

            json.dumps(report)

        ))

        conn.commit()

        return cursor.lastrowid


# ========================================
# FETCH REPLAY HISTORY
# ========================================

def get_replay_history():

    with closing(get_connection()) as conn:

        rows = conn.execute("""
            SELECT id, report_json
            FROM replays
            ORDER BY id DESC
            LIMIT 20
        """).fetchall()

        return [

            {
                "replay_id": row["id"],
                **json.loads(row["report_json"])
            }

            for row in rows
        ]
