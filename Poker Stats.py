from contextlib import closing
from datetime import date, datetime
from zoneinfo import ZoneInfo
from decimal import Decimal
from pathlib import Path
import sqlite3
import json
from uuid import uuid4

import pandas as pd
import streamlit as st
from native_play import render_game


DATABASE = Path(__file__).with_name("poker_stats.db")
MALAYSIA_TIME = ZoneInfo("Asia/Kuala_Lumpur")


def malaysia_now():
    return datetime.now(MALAYSIA_TIME)


def malaysia_today():
    return malaysia_now().date()


def connect():
    connection = sqlite3.connect(DATABASE)
    connection.execute("""CREATE TABLE IF NOT EXISTS profiles (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE
    )""")
    connection.execute("""CREATE TABLE IF NOT EXISTS sessions (
        id INTEGER PRIMARY KEY,
        session_date TEXT NOT NULL,
        profit_cents INTEGER NOT NULL,
        notes TEXT NOT NULL DEFAULT '',
        profile_id INTEGER NOT NULL DEFAULT 1
    )""")
    connection.execute("""CREATE TABLE IF NOT EXISTS games (
        id TEXT PRIMARY KEY,
        game_date TEXT NOT NULL,
        results TEXT NOT NULL
    )""")
    connection.execute("""CREATE TABLE IF NOT EXISTS current_game (
        slot INTEGER PRIMARY KEY CHECK (slot = 1),
        game_id TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        players TEXT NOT NULL
    )""")
    columns = {row[1] for row in connection.execute("PRAGMA table_info(sessions)")}
    if "profile_id" not in columns:
        connection.execute("ALTER TABLE sessions ADD COLUMN profile_id INTEGER NOT NULL DEFAULT 1")
    if "game_id" not in columns:
        connection.execute("ALTER TABLE sessions ADD COLUMN game_id TEXT")
        # Link older game records to matching poker-night sessions where possible.
        for game_id, game_date, results in connection.execute(
            "SELECT id, game_date, results FROM games ORDER BY rowid"
        ).fetchall():
            for row in json.loads(results):
                connection.execute(
                    """UPDATE sessions SET game_id = ? WHERE id = (
                        SELECT s.id FROM sessions s JOIN profiles p ON p.id = s.profile_id
                        WHERE s.game_id IS NULL AND s.session_date = ? AND s.notes = 'Poker night'
                        AND p.name = ? AND s.profit_cents = ? ORDER BY s.id LIMIT 1
                    )""",
                    (game_id, game_date, row["name"], row["profit"]),
                )
    connection.commit()
    return connection


def add_session(session_date, profit, notes, profile_id):
    cents = int(Decimal(str(profit)) * 100)
    with closing(connect()) as connection, connection:
        connection.execute(
            "INSERT INTO sessions (session_date, profit_cents, notes, profile_id) VALUES (?, ?, ?, ?)",
            (session_date.isoformat(), cents, notes.strip(), profile_id),
        )


def save_game(game_id, results, profile_names):
    if not isinstance(results, list) or not results:
        return False
    by_name = {name: profile_id for profile_id, name in profile_names.items()}
    cleaned = []
    try:
        for row in results:
            name = row["name"]
            if name not in by_name or any(item["name"] == name for item in cleaned):
                return False
            amounts = [Decimal(str(row[key])) for key in ("buyIn", "cashOut", "profitLoss")]
            amounts.append(Decimal(str(row.get("houseCut", 0))))
            if not all(amount.is_finite() for amount in amounts):
                return False
            buy_in, cash_out, profit, house_cut = [int(round(amount * 100)) for amount in amounts]
            cleaned.append({"name": name, "buy_in": buy_in, "cash_out": cash_out,
                            "profit": profit, "house_cut": house_cut})
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return False
    today = malaysia_today().isoformat()
    with closing(connect()) as connection, connection:
        inserted = connection.execute(
            "INSERT OR IGNORE INTO games (id, game_date, results) VALUES (?, ?, ?)",
            (game_id, today, json.dumps(cleaned)),
        )
        if inserted.rowcount:
            connection.executemany(
                "INSERT INTO sessions (session_date, profit_cents, notes, profile_id, game_id) VALUES (?, ?, ?, ?, ?)",
                [(today, row["profit"], "Poker night", by_name[row["name"]], game_id) for row in cleaned],
            )
        connection.execute("DELETE FROM current_game WHERE game_id = ?", (game_id,))
    return True


def save_buyins(game_id, players, profile_names):
    if not isinstance(players, list) or not players:
        return False
    valid_names = set(profile_names.values())
    rows = []
    try:
        for player in players:
            name = player["name"]
            amount = Decimal(str(player["buyIn"]))
            if name not in valid_names or not amount.is_finite() or amount < 0:
                return False
            if any(row["name"] == name for row in rows):
                return False
            rows.append({"name": name, "cents": int(round(amount * 100))})
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return False
    with closing(connect()) as connection, connection:
        connection.execute(
            """INSERT INTO current_game (slot, game_id, updated_at, players) VALUES (1, ?, ?, ?)
               ON CONFLICT(slot) DO UPDATE SET game_id=excluded.game_id,
               updated_at=excluded.updated_at, players=excluded.players""",
            (game_id, malaysia_now().isoformat(timespec="seconds"), json.dumps(rows)),
        )
    return True


def load_buyins():
    with closing(connect()) as connection:
        return connection.execute(
            "SELECT updated_at, players FROM current_game WHERE slot = 1"
        ).fetchone()


def load_games():
    with closing(connect()) as connection:
        return connection.execute(
            "SELECT id, game_date, results FROM games ORDER BY game_date DESC, rowid DESC"
        ).fetchall()


def delete_game(game_id):
    with closing(connect()) as connection, connection:
        connection.execute("DELETE FROM sessions WHERE game_id = ?", (game_id,))
        connection.execute("DELETE FROM games WHERE id = ?", (game_id,))


def load_sessions(profile_id):
    with closing(connect()) as connection:
        return pd.read_sql_query(
            "SELECT id, session_date, profit_cents, notes FROM sessions WHERE profile_id = ? ORDER BY session_date, id",
            connection, params=(profile_id,),
        )


def load_profiles():
    with closing(connect()) as connection:
        return pd.read_sql_query(
            """SELECT p.id, p.name, COUNT(s.id) AS sessions,
                      COALESCE(SUM(s.profit_cents), 0) AS net_cents
               FROM profiles p LEFT JOIN sessions s ON s.profile_id = p.id
               GROUP BY p.id, p.name ORDER BY net_cents DESC, p.name""", connection,
        )


def load_monthly_profiles(month_start, next_month_start):
    with closing(connect()) as connection:
        return pd.read_sql_query(
            """SELECT p.id, p.name, COUNT(s.id) AS sessions,
                      COALESCE(SUM(s.profit_cents), 0) AS net_cents
               FROM profiles p LEFT JOIN sessions s
                 ON s.profile_id = p.id AND s.session_date >= ? AND s.session_date < ?
               GROUP BY p.id, p.name ORDER BY net_cents DESC, p.name""",
            connection,
            params=(month_start.isoformat(), next_month_start.isoformat()),
        )


def save_profile(name, profile_id=None):
    name = name.strip()
    if not name:
        return False
    try:
        with closing(connect()) as connection, connection:
            if profile_id is None:
                connection.execute("INSERT INTO profiles (name) VALUES (?)", (name,))
            else:
                connection.execute("UPDATE profiles SET name = ? WHERE id = ?", (name, profile_id))
    except sqlite3.IntegrityError:
        return False
    return True


def delete_profile(profile_id):
    with closing(connect()) as connection, connection:
        connection.execute("DELETE FROM sessions WHERE profile_id = ?", (profile_id,))
        connection.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))


def update_session(session_id, session_date, profit, notes):
    cents = int(Decimal(str(profit)) * 100)
    with closing(connect()) as connection, connection:
        connection.execute(
            "UPDATE sessions SET session_date = ?, profit_cents = ?, notes = ? WHERE id = ?",
            (session_date.isoformat(), cents, notes.strip(), session_id),
        )


def delete_session(session_id):
    with closing(connect()) as connection, connection:
        connection.execute("DELETE FROM sessions WHERE id = ?", (session_id,))


def money(cents):
    sign = "-" if cents < 0 else ""
    return f"{sign}${abs(cents) / 100:,.2f}"


st.set_page_config(page_title="Straight Flush Sdn. Bhd.", page_icon="♠")

if not st.session_state.get("dashboard_open", False):
    st.title("♠ Straight Flush Sdn. Bhd.", anchor=False)
    st.subheader(" It's not gambling if there's skills involved.", anchor=False)
    st.write("Track your poker sessions, winnings and losses in one place.")
    if st.button("Enter dashboard", type="primary"):
        profiles = load_profiles()
        if profiles.empty:
            save_profile("My profile")
            profiles = load_profiles()
        st.session_state["active_profile"] = int(profiles.iloc[0]["id"])
        st.session_state["current_page"] = "Poker stats"
        st.session_state["dashboard_open"] = True
        st.rerun()
    st.stop()

compact = st.session_state.get("compact_sidebar", False)
st.markdown(
    f"""
    <style>
    [data-testid="stSidebarCollapseButton"] {{
        display: none !important;
    }}
    [data-testid="stSidebar"] {{
        border-radius: 0 16px 16px 0;
        {"width: 76px !important; min-width: 76px !important; max-width: 76px !important;" if compact else ""}
    }}
    [data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {{
        {"padding-left: 12px; padding-right: 12px;" if compact else ""}
    }}
    [data-testid="stSidebar"] [class*="st-key-nav_"] button,
    [data-testid="stSidebar"] [class*="st-key-active_nav_"] button {{
        border: 1px solid transparent;
        border-radius: 9px;
        justify-content: {"center" if compact else "flex-start"};
        min-height: 40px;
    }}
    [data-testid="stSidebar"] [class*="st-key-active_nav_"] button {{
        background: color-mix(in srgb, currentColor 12%, transparent);
        border-color: color-mix(in srgb, currentColor 15%, transparent);
        font-weight: 600;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

if compact:
    st.sidebar.markdown("**♠**")
    toggle = st.sidebar.button("", icon=":material/chevron_right:", help="Expand sidebar")
else:
    brand, controls = st.sidebar.columns([4, 1])
    brand.markdown("**♠ Straight Flush**")
    toggle = controls.button("", icon=":material/chevron_left:", help="Collapse sidebar")
if toggle:
    st.session_state["compact_sidebar"] = not compact
    st.rerun()

profiles = load_profiles()
profile_names = dict(zip(profiles["id"], profiles["name"]))
if not profile_names:
    st.session_state["dashboard_open"] = False
    st.rerun()
if not compact:
    st.sidebar.selectbox(
        "Profile",
        sorted(profile_names),
        format_func=lambda profile_id: profile_names[profile_id],
        key="active_profile",
    )
pages = {
    "Play": ("play", "playing_cards"),
    "Sessions": ("sessions", "history"),
    "Poker stats": ("poker_stats", "bar_chart"),
    "Leaderboard": ("leaderboard", "emoji_events"),
    "My profile": ("my_profile", "person"),
}
page = st.session_state.get("current_page", "Poker stats")
for name, (slug, icon) in pages.items():
    prefix = "active_nav" if name == page else "nav"
    with st.sidebar.container(key=f"{prefix}_{slug}"):
        if st.button(
            "" if compact else name,
            icon=f":material/{icon}:",
            help=name if compact else None,
            key=f"page_{slug}",
            width="stretch",
        ):
            st.session_state["current_page"] = name
            if name != "Play":
                st.session_state.pop("play_test_clicked", None)
                st.session_state.pop("play_name", None)
                st.session_state.pop("play_won", None)
                st.session_state.pop("play_view_only", None)
                st.session_state.pop("game_id", None)
                for key in ("native_phase", "native_divisor", "native_buyins",
                            "native_results", "native_adjusted", "native_adjusted_profits"):
                    st.session_state.pop(key, None)
                for key in ("native_phase", "native_divisor", "native_buyins",
                            "native_results", "native_adjusted", "native_adjusted_profits"):
                    st.session_state.pop(key, None)
            st.rerun()

profile_id = st.session_state.get("active_profile", min(profile_names))
if profile_id not in profile_names:
    profile_id = min(profile_names)

if st.sidebar.button(
    "" if compact else "Exit",
    icon=":material/logout:",
    help="Exit" if compact else None,
    width="stretch",
):
    st.session_state["dashboard_open"] = False
    st.rerun()

if page == "My profile":
    st.title("My profile", anchor=False)
    ranked_profiles = profiles.reset_index(drop=True)
    profile_rank = ranked_profiles.index[ranked_profiles["id"] == profile_id][0] + 1
    profile_stats = ranked_profiles.iloc[profile_rank - 1]
    st.subheader("Profile statistics", anchor=False)
    profile_sessions = load_sessions(profile_id)
    rank_column, profit_column, sessions_column, last_played_column = st.columns(4)
    rank_column.metric("Leaderboard place", f"#{profile_rank}")
    profit_column.metric("Net profit", money(profile_stats["net_cents"]))
    sessions_column.metric("Played sessions", len(profile_sessions))
    last_played = profile_sessions["session_date"].max() if not profile_sessions.empty else "—"
    last_played_column.caption("Last played")
    last_played_column.markdown(f"**{last_played}**")
    editor_name = st.text_input("Admin use only - Profile Editor", key="editor_name")
    if editor_name.strip() == "300300":
        st.subheader("Profile editor", anchor=False)
        with st.form("edit_profile_details"):
            edited_name = st.text_input("Profile name", value=profile_names[profile_id])
            save = st.form_submit_button("Save profile")
        if save:
            if save_profile(edited_name, profile_id):
                st.success("Profile updated.")
            else:
                st.error("Enter a unique, nonempty profile name.")
        with st.form("create_local_profile", clear_on_submit=True):
            new_profile_name = st.text_input("New profile name")
            create_profile = st.form_submit_button("Create profile")
        if create_profile:
            if save_profile(new_profile_name):
                st.session_state["flash_message"] = "Profile created."
                st.rerun()
            st.error("Enter a unique, nonempty profile name.")
        st.warning("Deleting this profile also permanently deletes its poker sessions.")
        delete_id = st.selectbox(
            "Profile to delete",
            sorted(profile_names),
            index=sorted(profile_names).index(profile_id),
            format_func=lambda item: profile_names[item],
        )
        confirm_profile_delete = st.checkbox("Confirm profile deletion")
        if st.button("Delete profile", disabled=not confirm_profile_delete):
            delete_profile(delete_id)
            if delete_id == profile_id:
                st.session_state.pop("active_profile", None)
                st.session_state["dashboard_open"] = False
                st.session_state["login_open"] = False
            else:
                st.session_state["flash_message"] = "Profile deleted."
            st.rerun()
    if message := st.session_state.pop("flash_message", None):
        st.success(message)
    st.stop()

if page == "Leaderboard":
    st.title("Leaderboard", anchor=False)
    def show_ranking(ranked_profiles):
        ranking = ranked_profiles.copy()
        ranking["Net profit"] = ranking["net_cents"].map(money)
        ranking = ranking.rename(columns={"name": "Profile", "sessions": "Sessions"})
        ranking = ranking[["Profile", "Sessions", "Net profit"]]
        ranking.insert(0, "Rank", range(1, len(ranking) + 1))
        st.dataframe(ranking, hide_index=True, width="stretch")

    st.subheader("All time leaderboard", anchor=False)
    show_ranking(profiles)
    today = malaysia_today()
    month_start = today.replace(day=1)
    next_month_start = date(today.year + (today.month == 12), today.month % 12 + 1, 1)
    st.subheader("Monthly leaderboard", anchor=False)
    show_ranking(load_monthly_profiles(month_start, next_month_start))
    st.stop()

if page == "Play":
    view_only = st.session_state.get("play_view_only", False)
    if view_only:
        st.title("Today's Poker Night", anchor=False)
        st.caption("View only · Latest saved buy-ins")
        st.button("Refresh buy-ins")
        snapshot = load_buyins()
        if snapshot is None:
            st.info("No current buy-ins have been saved.")
        else:
            updated_at, players_json = snapshot
            st.caption(f"Last saved {updated_at.replace('T', ' ')}")
            rows = json.loads(players_json)
            st.dataframe(
                pd.DataFrame([{"Player": row["name"], "Buy in (RM)": row["cents"] / 100} for row in rows]),
                hide_index=True, width="stretch",
            )
        st.stop()
    if st.session_state.get("play_won", False):
        if "game_id" not in st.session_state:
            st.session_state["game_id"] = str(uuid4())
        results = render_game(profile_names, save_buyins)
        if results is not None:
            if save_game(st.session_state["game_id"], results, profile_names):
                st.session_state["current_page"] = "Sessions"
                st.session_state["play_won"] = False
                for key in ("play_view_only", "play_name", "game_id", "last_buyins",
                            "native_phase", "native_divisor", "native_buyins",
                            "native_results", "native_adjusted", "native_adjusted_profits"):
                    st.session_state.pop(key, None)
                st.session_state["flash_message"] = "Game saved."
                st.rerun()
            else:
                st.error("Could not save this game. Check the player profiles and results.")
        st.stop()
    st.title("Play", anchor=False)
    play_name = st.text_input("Admin use only - Host Game", key="play_name", disabled=view_only)
    if st.button("View only", disabled=view_only):
        st.session_state["play_view_only"] = True
        st.rerun()
    if play_name.strip() == "300300":
        st.session_state["play_won"] = True
        st.rerun()
    st.stop()

if page == "Sessions":
    st.title("Sessions", anchor=False)
    st.caption("House takes 5% of winners’ profits for F&B and other expenses.")
    session_secret = st.text_input("Admin use only", key="sessions_admin_name")
    if message := st.session_state.pop("flash_message", None):
        st.success(message)
    games = load_games()
    if not games:
        st.info("Completed poker nights will appear here.")
    for game_id, game_date, results_json in games:
        with st.expander(f"Poker night · {game_date}", expanded=True):
            rows = json.loads(results_json)
            table = pd.DataFrame([
                {
                    "Player": row["name"],
                    "Buy in (RM)": row["buy_in"] / 100,
                    "Cash out (RM)": row["cash_out"] / 100,
                    "House cut (RM)": row.get("house_cut", 0) / 100,
                    "Profit / loss (RM)": row["profit"] / 100,
                }
                for row in rows
            ])
            st.dataframe(table, hide_index=True, width="stretch")
            if session_secret.strip() == "300300":
                confirmed = st.checkbox("Confirm game deletion", key=f"confirm_game_{game_id}")
                if st.button("Delete game", key=f"delete_game_{game_id}", disabled=not confirmed):
                    delete_game(game_id)
                    st.session_state["flash_message"] = "Game deleted."
                    st.rerun()
    st.stop()

st.title("♠ Straight Flush Sdn. Bhd.", anchor=False)

if message := st.session_state.pop("flash_message", None):
    st.success(message)

editor_unlocked = False
if page == "Poker stats":
    editor_name = st.text_input("Admin use only", key="session_editor_name")
    editor_unlocked = editor_name.strip() == "300300"
    if editor_unlocked:
        st.subheader("Add a session", anchor=False)
        add_revision = st.session_state.get("add_revision", 0)
        with st.form(f"add_session_{add_revision}"):
            session_date = st.date_input("Session date", value=malaysia_today(), key=f"add_date_{add_revision}")
            result = st.radio(
                "Result", ["Win", "Loss", "Break even"], horizontal=True, key=f"add_result_{add_revision}"
            )
            amount = st.number_input(
                "Amount ($)", min_value=0.0, step=0.01, format="%.2f", key=f"add_amount_{add_revision}"
            )
            notes = st.text_input("Notes (optional)", key=f"add_notes_{add_revision}")
            save_column, reset_column = st.columns(2)
            submitted = save_column.form_submit_button("Save session")
            reset = reset_column.form_submit_button("Reset")

        if reset:
            st.session_state["add_revision"] = add_revision + 1
            st.rerun()

        if submitted:
            if result != "Break even" and amount <= 0:
                st.error("Enter an amount greater than zero.")
            else:
                profit = 0 if result == "Break even" else amount if result == "Win" else -amount
                add_session(session_date, profit, notes, profile_id)
                st.success("Session saved.")

sessions = load_sessions(profile_id)
st.subheader("Summary", anchor=False)
profits = sessions["profit_cents"]
winnings = int(profits[profits > 0].sum())
losses = int(profits[profits < 0].sum())
columns = st.columns(4)
columns[0].metric("Total winnings", money(winnings))
columns[1].metric("Total losses", money(abs(losses)))
columns[2].metric("Net profit", money(winnings + losses))
columns[3].metric("Sessions", len(sessions))

if sessions.empty:
    st.info("Add your first session to see your history and profit graph.")
else:
    sessions["session_date"] = pd.to_datetime(sessions["session_date"])
    st.subheader("Cumulative profit", anchor=False)
    chart = pd.DataFrame(
        {"Net profit ($)": sessions["profit_cents"].cumsum().to_numpy() / 100},
        index=sessions["session_date"],
    )
    st.line_chart(chart)

    st.subheader("Session history", anchor=False)
    history = sessions.iloc[::-1].drop(columns="id").copy()
    history["profit_cents"] = history["profit_cents"].map(money)
    history["session_date"] = history["session_date"].dt.strftime("%Y-%m-%d")
    history = history.rename(
        columns={"session_date": "Date", "profit_cents": "Profit / loss", "notes": "Notes"}
    )
    st.dataframe(history, hide_index=True, width="stretch")

    if editor_unlocked:
        st.subheader("Edit or delete a session", anchor=False)
        records = sessions.set_index("id")
        session_ids = list(reversed(records.index.tolist()))

        def session_label(session_id):
            row = records.loc[session_id]
            return f"{row['session_date']:%Y-%m-%d} · {money(row['profit_cents'])} · #{session_id}"

        selected_id = st.selectbox("Select a session", session_ids, format_func=session_label)
        selected = records.loc[selected_id]
        revision = st.session_state.get("edit_revision", 0)
        with st.form(f"edit_session_{selected_id}_{revision}"):
            edited_date = st.date_input("Edit date", value=selected["session_date"].date())
            edited_profit = st.number_input(
                "Edit profit / loss ($)",
                value=float(selected["profit_cents"]) / 100,
                step=0.01,
                format="%.2f",
                help="Use a negative amount for a loss and zero for break even.",
            )
            edited_notes = st.text_input("Edit notes", value=selected["notes"])
            save_edit = st.form_submit_button("Save changes")

        if save_edit:
            update_session(selected_id, edited_date, edited_profit, edited_notes)
            st.session_state["edit_revision"] = revision + 1
            st.session_state["flash_message"] = "Session updated."
            st.rerun()

        confirm_delete = st.checkbox("Confirm deletion", key=f"confirm_delete_{selected_id}")
        if st.button("Delete session", disabled=not confirm_delete):
            delete_session(selected_id)
            st.session_state["flash_message"] = "Session deleted."
            st.rerun()
