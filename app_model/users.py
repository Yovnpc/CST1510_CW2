"""
users.py - Week 10: everything about users, now stored in the database.

Passwords are validated before hashing, and failed logins are tracked in SQLite.
register_user and login_user keep the same shape: they return (True or False, message).
"""

import math
import re
import sqlite3
import time
import pyotp
import bcrypt


MAX_FAILED_ATTEMPTS = 3
LOCKOUT_SECONDS = 5 * 60   #60 * how many minutes for timeout. easier to edit this way


# ---- passwords (Week 9) -----------------------------------------------------

def password_requirements(password):
    """Return a list of password requirements that are not met."""
    missing = []
    # RegEX
    if len(password) < 8:
        missing.append("at least 8 characters")
    if not re.search(r"[A-Z]", password):
        missing.append("an uppercase letter (A-Z)")
    if not re.search(r"[a-z]", password):
        missing.append("a lowercase letter (a-z)")
    if not re.search(r"[0-9]", password):
        missing.append("a number (0-9)")
    if not re.search(r"[^\w\s]|_", password):
        missing.append("a special character (e.g. !, @, #, $)")
    return missing


def generate_hash(password):
    """Turn a password into a bcrypt hash (returned as text)."""
    byte_password = password.encode("utf-8")
    # Generate a random salt before hashing the password.
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(byte_password, salt)
    return hashed.decode("utf-8")


def is_valid_hash(password, hashed):
    """True if the password matches the stored hash."""
    # Compare the entered password with the stored hash.
    byte_password = password.encode("utf-8")
    if len(byte_password) > 72:
        return False
    return bcrypt.checkpw(byte_password, hashed.encode("utf-8"))


# ---- SQL: create, read, update, delete -------------------------------------

def add_user(conn, username, password_hash, role="user"):
    """INSERT one user. Raises sqlite3.IntegrityError if the username is taken."""
    cur = conn.cursor()
    # Use SQL parameters to safely insert user values.
    cur.execute(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        (username, password_hash, role),
    )
    conn.commit()


def get_user(conn, username):
    """SELECT one user: (id, username, password_hash, role), or None."""
    cur = conn.cursor()
    cur.execute("SELECT id, username, password_hash, role FROM users WHERE username = ?", (username,))
    return cur.fetchone()


def get_all_users(conn):
    """SELECT every user."""
    cur = conn.cursor()
    cur.execute("SELECT id, username, password_hash, role FROM users")
    return cur.fetchall()


def update_role(conn, username, new_role):
    """UPDATE one user's role."""
    cur = conn.cursor()
    cur.execute("UPDATE users SET role = ? WHERE username = ?", (new_role, username))
    conn.commit()


def delete_user(conn, username):
    """DELETE one user. (Without the WHERE it would delete everybody!)"""
    cur = conn.cursor()
    cur.execute("DELETE FROM users WHERE username = ?", (username,))
    conn.commit()


# ---- register and log in (Week 9, now using the database) --------------------

def register_user(conn, username, password):
    """Add a new user. Returns (True or False, a message)."""
    # Remove extra spaces and validate the registration details.
    username = username.strip()
    if username == "":
        return False, "Username cannot be empty."
    missing = password_requirements(password)
    if missing:
        return False, "Password must contain: " + ", ".join(missing) + "."
    # bcrypt accepts passwords of at most 72 bytes.
    if len(password.encode("utf-8")) > 72:
        return False, "Password is too long. Use at most 72 UTF-8 bytes."
    try:
        # Store the password hash instead of the plain password.
        add_user(conn, username, generate_hash(password))
    except sqlite3.IntegrityError:          # the UNIQUE rule on username
        return False, "That username is already taken."
    return True, "Registered. You can log in now."


def login_user(conn, username, password):
    """Check a username and password. Returns (True or False, a message)."""
    # Lock the database for this check/update to avoid simultaneous attempts.
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute(
            "SELECT id, password_hash, failed_attempts, locked_at "
            "FROM users WHERE username = ?", (username.strip(),)
        ).fetchone()
        if user is None:
            return False, "Wrong username or password."

        user_id, password_hash, attempts, locked_at = user
        now = time.time()

        # Block login until the timeout ends, even with the correct password.
        if attempts >= MAX_FAILED_ATTEMPTS and locked_at is not None:
            remaining = math.ceil(LOCKOUT_SECONDS - (now - locked_at))
            if remaining > 0:
                return False, f"Account temporarily locked. Try again in {remaining} seconds."
            # Start a fresh set of attempts after the timeout.
            attempts = 0

        if is_valid_hash(password, password_hash):
            conn.execute("UPDATE users SET failed_attempts = 0 WHERE id = ?", (user_id,))
            return True, "Welcome back!"

        # Save failed attempts and the time of the most recent lockout.
        attempts += 1
        if attempts >= MAX_FAILED_ATTEMPTS:
            conn.execute(
                "UPDATE users SET failed_attempts = ?, locked_at = ? WHERE id = ?",
                (attempts, int(time.time()), user_id),
            )
            return False, f"Account locked after {MAX_FAILED_ATTEMPTS} failed attempts. Try again in {LOCKOUT_SECONDS // 60} minutes."

        conn.execute("UPDATE users SET failed_attempts = ? WHERE id = ?", (attempts, user_id))
        return False, f"Wrong username or password. {MAX_FAILED_ATTEMPTS - attempts} attempt(s) remaining."


def migrate_users_file(conn, path):
    """Copy the users from the Week 9 users.txt into the database. Returns how many were added."""
    if not path.exists():
        return 0
    added = 0
    # Read legacy usernames and hashes from the text file.
    with open(path, "r") as file:
        for line in file:
            name, password_hash = line.strip().split(",", 1)
            # Skip accounts that already exist in SQLite.
            if get_user(conn, name) is None:
                add_user(conn, name, password_hash)
                added += 1
    return added

def otp_is_set(conn, user_id):
    """Check whether the user has set up an authenticator."""
    row = conn.execute(
        "SELECT otp_secret IS NOT NULL FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()
    return bool(row and row[0])

def verify_otp(conn, user_id, code, setup_secret=None):
    """Verify the OTP and track failed attempts."""

    with conn:
        conn.execute("BEGIN IMMEDIATE")

        row = conn.execute(
            "SELECT otp_secret, otp_last_step, otp_failed_attempts, "
            "otp_locked_at, failed_attempts, locked_at "
            "FROM users WHERE id = ?", (user_id,)
        ).fetchone()

        if row is None:
            return False, "Account not found."

        secret, last_step, attempts, locked_at, password_attempts, password_locked_at = row
        now = int(time.time())

        # Check whether the password lockout is active.
        if password_attempts >= MAX_FAILED_ATTEMPTS and password_locked_at is not None:
            if now - password_locked_at < LOCKOUT_SECONDS:
                return False, "Account temporarily locked."

        # Check whether the OTP lockout is active.
        if attempts >= MAX_FAILED_ATTEMPTS and locked_at is not None:
            if now - locked_at < LOCKOUT_SECONDS:
                return False, "OTP temporarily locked. Try again later."
            attempts = 0

        # Use the saved key or the first-time setup key.
        secret = secret or setup_secret

        if not secret:
            return False, "Authenticator setup expired."

        step = now // 30

        # Verify the OTP and prevent code reuse.
        if re.fullmatch(r"[0-9]{6}", code) and step > last_step:
            if pyotp.TOTP(secret).verify(code, for_time=now):
                conn.execute(
                    "UPDATE users SET otp_secret = ?, otp_last_step = ?, "
                    "otp_failed_attempts = 0 WHERE id = ?",
                    (secret, step, user_id)
                )
                return True, "OTP verified."

        # Record incorrect OTP attempts.
        attempts += 1

        if attempts >= MAX_FAILED_ATTEMPTS:
            conn.execute(
                "UPDATE users SET otp_failed_attempts = ?, otp_locked_at = ? WHERE id = ?",
                (attempts, now, user_id)
            )
            return False, "OTP locked for 5 minutes."

        conn.execute(
            "UPDATE users SET otp_failed_attempts = ? WHERE id = ?",
            (attempts, user_id)
        )

        return False, f"Invalid or reused OTP. {MAX_FAILED_ATTEMPTS - attempts} attempt(s) remaining."