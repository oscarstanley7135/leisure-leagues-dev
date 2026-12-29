"""Run the Longest 30 Streamlit app from the repository root."""

import hmac
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from threading import Lock
from time import monotonic

import streamlit as st
from dotenv import dotenv_values

# The Streamlit CLI can put only the entrypoint directory on the import path.
# Add its parent so the app and shared scripts resolve from this checkout.
repo_root = str(Path(__file__).resolve().parents[1])
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

from app.dashboard import clear_dashboard_cache, show_dashboard
from app.database import DataError, Database
from app.fixtures import TEAM_NAME
from app.match_forms import show_admin_match, show_guest_ratings
from scripts.supabase_config import ENV_FILE


def admin_login():
    password = os.environ.get("APP_ADMIN_PASSWORD") or dotenv_values(ENV_FILE).get("APP_ADMIN_PASSWORD")
    if not password:
        st.info("Set APP_ADMIN_PASSWORD in Streamlit Secrets or the local environment to enable admin access.")
        return False
    if st.session_state.get("is_admin"):
        if st.sidebar.button("Sign Out", icon=":material/logout:", width="stretch"):
            st.session_state.pop("is_admin", None)
            st.rerun()
        return True

    with st.form("admin_login", clear_on_submit=True):
        attempt = st.text_input("Admin Password", type="password")
        login = st.form_submit_button("Sign In", type="primary", width="stretch")
    if login:
        if monotonic() < st.session_state.get("try_admin_after", 0):
            st.error("Wait a few seconds before trying again.")
        elif hmac.compare_digest(attempt.encode("utf-8"), password.encode("utf-8")):
            st.session_state["is_admin"] = True
            st.rerun()
        else:
            st.session_state["try_admin_after"] = monotonic() + 3
            st.error("That password did not match.")
    return False


@st.cache_resource
def refresh_state():
    return Lock(), {}


def show_refresh():
    st.subheader("Refresh From Leisure Leagues")
    if st.get_option("server.address") not in {"localhost", "127.0.0.1", "::1"}:
        st.info("Refresh is available when the app is running on the local scraper machine with a loopback address.")
        return

    lock, last_success = refresh_state()
    for column, target in zip(st.columns(2), ("division", "fixtures"), strict=True):
        with column:
            label = target.capitalize()
            if st.button(f"Refresh {label}", key=f"refresh_{target}", width="stretch"):
                if not lock.acquire(blocking=False):
                    st.info("A refresh is already running.")
                else:
                    try:
                        root = ENV_FILE.parents[1]
                        with st.spinner(f"Refreshing {label.lower()}…"):
                            result = subprocess.run(
                                [sys.executable, str(root / "scripts" / "load_supabase.py"), "--table", target],
                                cwd=root, capture_output=True, text=True, timeout=240, check=False,
                            )
                        if result.returncode == 0:
                            last_success[target] = datetime.now().astimezone()
                            clear_dashboard_cache()
                            st.success(f"{label} refreshed.")
                        else:
                            st.error(f"{label} refresh failed. Run the loader locally with --table {target} --dry-run to diagnose it.")
                    except (OSError, subprocess.TimeoutExpired):
                        st.error(f"Could not finish the {label.lower()} refresh. Check the dashboard before retrying.")
                    finally:
                        lock.release()
            last = last_success.get(target)
            st.caption(f"Last successful refresh · {last:%d %b %Y %H:%M %Z}" if last else "No refresh this session of the server.")


def show_notice():
    if message := st.session_state.pop("notice", None):
        st.success(message)


def dashboard_page():
    st.title("Dashboard", anchor=False)
    try:
        with Database() as db:
            show_dashboard(db)
    except DataError as error:
        st.error(str(error))


def ratings_page():
    st.title("Rate Players", anchor=False)
    show_notice()
    try:
        with Database() as db:
            show_guest_ratings(db)
    except DataError as error:
        st.error(str(error))


def admin_page():
    st.title("Admin", anchor=False)
    if not admin_login():
        return
    show_notice()
    section = st.segmented_control(
        "Admin View", ["Match Info", "Refresh Data"], default="Match Info", required=True, key="admin_view",
    )
    try:
        if section == "Refresh Data":
            show_refresh()
        else:
            with Database() as db:
                show_admin_match(db)
    except DataError as error:
        st.error(str(error))


def main():
    sections = [
        st.Page(dashboard_page, title="Dashboard", icon=":material/leaderboard:", url_path="dashboard",
                help="Fixtures, league standings, and player performance."),
        st.Page(ratings_page, title="Rate Players", icon=":material/star_rate:", url_path="ratings",
                help="Submit or redo a ballot for the active match."),
        st.Page(admin_page, title="Admin", icon=":material/settings:", url_path="admin",
                help="Load a match roster and refresh fixtures or standings."),
    ]

    def home_page():
        st.title("Longest :red[30]", anchor=False)
        st.caption("Six-a-Side Football")
        with st.container(gap="medium"):
            for destination in sections:
                with st.card(destination.title, icon=destination.icon, elevated=True, border=True):
                    st.caption(destination.help)
                    st.page_link(destination, label=f"Open {destination.title}", icon=":material/arrow_forward:", width="stretch")

    home = st.Page(home_page, title="Home", icon=":material/home:", default=True,
                   help="Return to the Longest 30 home screen.")
    pages = [home, *sections]
    current = st.navigation(pages, position="hidden")
    on_home = current.url_path == home.url_path
    st.set_page_config(
        page_title=f"{current.title} · {TEAM_NAME}", page_icon=":material/sports_soccer:", layout="centered",
        initial_sidebar_state="collapsed" if on_home else "expanded",
    )
    if not on_home:
        with st.sidebar:
            st.header(TEAM_NAME, anchor=False)
            for destination in pages:
                st.page_link(destination, width="stretch")
    current.run()


if __name__ == "__main__":
    main()
