"""
main.py - Week 11: the home page. Register and log in here.

Run it:  streamlit run main.py
"""

import streamlit as st
import time
import pyotp
from app_model.users import otp_is_set, verify_otp

from app_model.db import connect_database
from app_model.schema import create_user_table
from app_model.session import init_session, log_in, log_out
from app_model.users import get_user, login_user, register_user, password_requirements
from pathlib import Path
from app_model.records import load_csv

from app_model.recovery import (
    SECURITY_QUESTIONS, recovery_is_set,
    set_recovery_question, reset_password
)

st.set_page_config(page_title="Quakewatch", layout="wide",page_icon="🗺")
# Set up the login state before displaying the page.
init_session()

# Make sure the users table is ready.
conn = connect_database()
create_user_table(conn)
# Load earthquake records if the table does not exist.
if not conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table' AND name='records'"
).fetchone():
    load_csv(conn, Path(__file__).parent / "DATA" / "raw.csv")

st.title("Quakewatch")

# Show the home page and logout option to logged-in users.
if st.session_state["logged_in"]:
    st.success(f"You are logged in as {st.session_state['username']}.")
    st.write("Use the menu on the left: **Data**, **Dashboard** and **Manage**.")
    # Set up password recovery.
    if not recovery_is_set(conn, st.session_state["username"]):
        st.subheader("Set up password recovery")

        with st.form("security_question_form"):
            question = st.selectbox("Security question", SECURITY_QUESTIONS)
            answer = st.text_input("Your private answer", type="password")
            saved = st.form_submit_button("Save security question")

        if saved:
            ok, message = set_recovery_question(
                conn, st.session_state["username"], question, answer
            )

            if ok:
                st.success(message)
            else:
                st.error(message)

    if st.button("Log out"):
        log_out()
        st.rerun()
elif st.session_state.get("otp_pending"):                             
    pending = st.session_state["otp_pending"]

    # Cancel or expire the OTP challenge.
    if time.time() >= pending["expires"] or st.button("Cancel"):
        del st.session_state["otp_pending"]
        st.rerun()

    st.subheader("Verify your OTP")

    # Display the setup key on first-time enrollment.
    if pending["secret"]:
        st.info("Add Quakewatch to your authenticator using this setup key.")
        st.code(pending["secret"])

    with st.form("otp_form"):
        code = st.text_input("6-digit OTP", max_chars=6, type="password")
        submitted = st.form_submit_button("Verify OTP")

    if submitted:
        ok, message = verify_otp(
            conn, pending["id"], code, pending["secret"]
        )

        if ok:
            user = get_user(conn, pending["username"])
            del st.session_state["otp_pending"]

            if user and user[0] == pending["id"]:
                log_in(user[1], user[3])

            st.rerun()
        else:
            st.error(message)        
else:
    login_tab, register_tab, forgot_tab = st.tabs(["Log in", "Register", "Forgot password"])

    # Check the submitted username and password.
    with login_tab:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Log in",type="primary")
        if submitted:
            ok, message = login_user(conn, username, password)
            if ok:
                user = get_user(conn, username.strip())
                # OTP verification instead of logging in immediately
                st.session_state["otp_pending"] = {
                    "id": user[0],
                    "username": user[1],
                    "expires": time.time() + 300,
                    "secret": None if otp_is_set(conn, user[0]) else pyotp.random_base32()
                }

                st.rerun()         # the username and role stored in the database
            else:
                st.error(message)

    # Create an account after checking the password confirmation.
    with register_tab:
        with st.form("register_form"):
            new_name = st.text_input("Choose a username")
            new_password = st.text_input("Choose a password", type="password")
            st.caption("Use at least 8 characters, including uppercase, lowercase, a number and a special character.")
            confirm = st.text_input("Confirm password", type="password")
            registered = st.form_submit_button("Register")
        if registered:
            # Show all missing password rules and confirmation errors.
            missing = password_requirements(new_password)
            if missing:
                st.error("Password must contain: " + ", ".join(missing) + ".")
            if len(new_password.encode("utf-8")) > 72:
                st.error("Password is too long. Use at most 72 UTF-8 bytes.")
            if new_password != confirm:
                st.error("The two passwords do not match.")
            if not missing and len(new_password.encode("utf-8")) <= 72 and new_password == confirm:
                ok, message = register_user(conn, new_name, new_password)
                if ok:
                    st.success(message)
                else:
                    st.error(message)
        with forgot_tab:
            st.subheader("Reset password")

            with st.form("forgot_password_form"):
                recovery_name = st.text_input("Your username")
                question = st.selectbox("Security question", SECURITY_QUESTIONS)
                answer = st.text_input("Security answer", type="password")
                code = st.text_input("Authenticator OTP", max_chars=6, type="password")
                new_password = st.text_input("New password", type="password")
                confirm = st.text_input("Confirm new password", type="password")
                reset = st.form_submit_button("Reset password")

            if reset:
                if new_password != confirm:
                    st.error("Passwords do not match.")
                else:
                    ok, message = reset_password(
                        conn, recovery_name, question, answer, code, new_password
                    )

                    if ok:
                        st.success(message)
                    else:
                        st.error(message)
conn.close()