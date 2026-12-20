"""
schema.py - Week 10: create the tables.
"""

def create_user_table(conn):
    """Create or upgrade the users table without overwriting existing users."""
    with conn:
        conn.execute("BEGIN IMMEDIATE")  #prevents conflicting writes by allowing only one write transaction at a time
        cur = conn.cursor()               # Create unique usernames and store password hashes with user roles.
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                username        TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash   TEXT NOT NULL,
                role            TEXT DEFAULT 'user',
                failed_attempts INTEGER NOT NULL DEFAULT 0,
                locked_at       INTEGER DEFAULT NULL
            )
        """)

        # Add security columns to databases created by older versions.
        columns = {row[1] for row in cur.execute("PRAGMA table_info(users)")}
        if "failed_attempts" not in columns:
            cur.execute("ALTER TABLE users ADD COLUMN failed_attempts INTEGER NOT NULL DEFAULT 0")
        if "locked_at" not in columns:
            cur.execute("ALTER TABLE users ADD COLUMN locked_at INTEGER DEFAULT NULL")
        # Add OTP security fields to the users table.
        otp_columns = {
            "otp_secret": "TEXT",
            "otp_last_step": "INTEGER NOT NULL DEFAULT -1",
            "otp_failed_attempts": "INTEGER NOT NULL DEFAULT 0",
            "otp_locked_at": "INTEGER",
            "security_question": "TEXT",
            "security_answer_hash": "TEXT",
            "recovery_failed_attempts": "INTEGER NOT NULL DEFAULT 0",
            "recovery_locked_at": "INTEGER"
        }

        for name, definition in otp_columns.items():
            if name not in columns:
                cur.execute(f"ALTER TABLE users ADD COLUMN {name} {definition}")