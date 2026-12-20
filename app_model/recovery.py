import re
import time
import pyotp

from app_model.users import (
    generate_hash, is_valid_hash, password_requirements,
    MAX_FAILED_ATTEMPTS, LOCKOUT_SECONDS
)

SECURITY_QUESTIONS = [
    "What is a private recovery phrase you chose?",
    "What was your childhood nickname?",
    "What was the name of your first pet?"
]


def recovery_is_set(conn, username):
    # Check whether the user has set a security question.
    row = conn.execute(
        "SELECT security_answer_hash FROM users WHERE username = ?",
        (username,)
    ).fetchone()

    return bool(row and row[0])


def set_recovery_question(conn, username, question, answer):
    # Normalise the answer before hashing.
    answer = answer.strip().casefold()

    if question not in SECURITY_QUESTIONS:
        return False, "Choose a security question."

    if not 6 <= len(answer.encode("utf-8")) <= 72:
        return False, "Use a private answer between 6 and 72 bytes."

    with conn:
        cursor = conn.execute(
            "UPDATE users SET security_question = ?, security_answer_hash = ? "
            "WHERE username = ? AND otp_secret IS NOT NULL AND security_answer_hash IS NULL",
            (question, generate_hash(answer), username)
        )

    if cursor.rowcount != 1:
        return False, "Recovery setup unavailable or already completed."

    return True, "Security question saved."


def reset_password(conn, username, question, answer, code, new_password):
    # Apply the existing password requirements.
    missing = password_requirements(new_password)

    if missing:
        return False, "Password must contain: " + ", ".join(missing)

    if len(new_password.encode("utf-8")) > 72:
        return False, "Password is too long."

    with conn:
        conn.execute("BEGIN IMMEDIATE")

        row = conn.execute(
            "SELECT id, security_question, security_answer_hash, "
            "otp_secret, otp_last_step, recovery_failed_attempts, "
            "recovery_locked_at, otp_failed_attempts, otp_locked_at "
            "FROM users WHERE username = ?", (username.strip(),)
        ).fetchone()

        if row is None:
            return False, "Invalid recovery details."

        user_id, saved_question, answer_hash, secret, last_step, attempts, locked_at, otp_attempts, otp_locked_at = row

        now = int(time.time())

        if not answer_hash or not secret:
            return False, "Invalid recovery details."

        # Check whether OTP verification is locked.
        if otp_attempts >= MAX_FAILED_ATTEMPTS and otp_locked_at is not None:
            if now - otp_locked_at < LOCKOUT_SECONDS:
                return False, "Recovery temporarily unavailable. Try again later."

        # Check the recovery timeout.
        if attempts >= MAX_FAILED_ATTEMPTS and locked_at is not None:
            if now - locked_at < LOCKOUT_SECONDS:
                return False, "Recovery temporarily unavailable. Try again later."
            attempts = 0

        # Verify the security answer.
        answer_ok = (
            question == saved_question
            and is_valid_hash(answer.strip().casefold(), answer_hash)
        )

        # Verify the OTP and prevent reuse.
        step = now // 30

        otp_ok = (
            bool(re.fullmatch(r"[0-9]{6}", code))
            and step > last_step
            and pyotp.TOTP(secret).verify(code, for_time=now)
        )

        if answer_ok and otp_ok:
            # Update the password hash and reset failed attempts.
            conn.execute(
                "UPDATE users SET password_hash = ?, failed_attempts = 0, "
                "recovery_failed_attempts = 0, otp_failed_attempts = 0, otp_last_step = ? "
                "WHERE id = ?",
                (generate_hash(new_password), step, user_id)
            )

            return True, "Password reset. Log in with your new password."

        # Lock recovery after three incorrect attempts.
        attempts += 1

        if attempts >= MAX_FAILED_ATTEMPTS:
            locked_at = now

        conn.execute(
            "UPDATE users SET recovery_failed_attempts = ?, recovery_locked_at = ? "
            "WHERE id = ?", (attempts, locked_at, user_id)
        )

        return False, "Invalid recovery details."