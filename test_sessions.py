import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from streamlit.testing.v1 import AppTest
import streamlit as st
from native_play import divide_profits


def click_button(app, label):
    next(button for button in app.button if button.label == label).click().run()


def copy_app(directory):
    root = Path(__file__).parent
    app_path = Path(directory) / "Poker Stats.py"
    shutil.copyfile(root / "Poker Stats.py", app_path)
    shutil.copyfile(root / "native_play.py", Path(directory) / "native_play.py")
    return app_path


class SessionEditingTest(unittest.TestCase):
    def setUp(self):
        st.cache_data.clear()

    def tearDown(self):
        st.cache_data.clear()

    def test_buyins_autosave_on_change(self):
        with tempfile.TemporaryDirectory() as directory:
            app_path = copy_app(directory)
            app = AppTest.from_file(str(app_path)).run()
            click_button(app, "Enter dashboard")
            click_button(app, "Host game")
            app.multiselect[0].set_value(["My profile"]).run()
            click_button(app, "Continue")

            def saved_players():
                with closing(sqlite3.connect(app_path.with_name("poker_stats.db"))) as connection:
                    import json
                    payload = connection.execute("SELECT players FROM current_game WHERE slot = 1").fetchone()[0]
                    return json.loads(payload)["players"]

            self.assertEqual(saved_players()[0]["cents"], 5000)
            click_button(app, "+")
            self.assertFalse(app.exception)
            self.assertEqual(saved_players()[0]["cents"], 10000)
            click_button(app, "−")
            self.assertEqual(saved_players()[0]["cents"], 5000)

    def test_game_history_paginates(self):
        with tempfile.TemporaryDirectory() as directory:
            app_path = copy_app(directory)
            app = AppTest.from_file(str(app_path)).run()
            click_button(app, "Enter dashboard")
            with closing(sqlite3.connect(app_path.with_name("poker_stats.db"))) as connection:
                connection.executemany(
                    "INSERT INTO games (id, game_date, results) VALUES (?, '2026-01-01', '[]')",
                    [(f"game-{index:02}",) for index in range(12)],
                )
                connection.commit()
            st.cache_data.clear()
            click_button(app, "Sessions")
            self.assertEqual(len(app.expander), 10)
            next(widget for widget in app.selectbox if widget.label == "History page").set_value(2).run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.expander), 2)

    def test_proportional_adjustment(self):
        self.assertEqual(divide_profits([2.5, 2.5], 0), [0, 0])
        self.assertEqual(divide_profits([30, -20], 2), [18, -20])
        self.assertEqual(divide_profits([10, -15], 0), [10, -10])

    def test_rake_fund_cashout_requires_secret_and_updates_balance(self):
        with tempfile.TemporaryDirectory() as directory:
            app_path = copy_app(directory)
            app = AppTest.from_file(str(app_path)).run()
            click_button(app, "Enter dashboard")
            with closing(sqlite3.connect(app_path.with_name("poker_stats.db"))) as connection:
                connection.execute(
                    "INSERT INTO games (id, game_date, results, rake_cents) VALUES ('test', '2026-12-24', '[]', 2500)"
                )
                connection.commit()
            st.cache_data.clear()
            app.run()
            self.assertEqual(next(item.value for item in app.metric if item.label == "Available fund"), "RM25.00")
            click_button(app, "View rake breakdown")
            self.assertFalse(any(item.label == "Cash-out amount (RM)" for item in app.number_input))
            next(item for item in app.text_input if item.label == "Secret text to record a cash-out").set_value("300300").run()
            next(item for item in app.number_input if item.label == "Cash-out amount (RM)").set_value(10.0)
            next(item for item in app.text_input if item.label == "What is it for?").set_value("Snacks")
            click_button(app, "Record cash-out")
            self.assertFalse(app.exception)
            self.assertEqual(next(item.value for item in app.metric if item.label == "Available house fund"), "RM15.00")
            with closing(sqlite3.connect(app_path.with_name("poker_stats.db"))) as connection:
                self.assertEqual(connection.execute("SELECT amount_cents, purpose FROM rake_cashouts").fetchone(), (1000, "Snacks"))
            click_button(app, "Back to Play")
            self.assertEqual(next(item.value for item in app.metric if item.label == "Available fund"), "RM15.00")
            click_button(app, "View rake breakdown")
            next(item for item in app.text_input if item.label == "Secret text to record a cash-out").set_value("300300").run()
            delete_button = next(item for item in app.button if item.label == "Delete cash-out")
            self.assertTrue(delete_button.disabled)
            next(item for item in app.checkbox if item.label == "Confirm cash-out deletion").check().run()
            click_button(app, "Delete cash-out")
            self.assertFalse(app.exception)
            self.assertEqual(next(item.value for item in app.metric if item.label == "Available house fund"), "RM25.00")

    def test_leaderboards_show_top_ten(self):
        with tempfile.TemporaryDirectory() as directory:
            app_path = copy_app(directory)
            app = AppTest.from_file(str(app_path)).run()
            click_button(app, "Enter dashboard")
            today = datetime.now(ZoneInfo("Asia/Kuala_Lumpur")).date().isoformat()
            with closing(sqlite3.connect(app_path.with_name("poker_stats.db"))) as connection:
                for index in range(12):
                    cursor = connection.execute("INSERT INTO profiles (name) VALUES (?)", (f"Player {index}",))
                    connection.execute(
                        "INSERT INTO sessions (session_date, profit_cents, profile_id) VALUES (?, ?, ?)",
                        (today, index * 100, cursor.lastrowid),
                    )
                connection.commit()
            st.cache_data.clear()
            app.run()
            click_button(app, "Leaderboard")
            self.assertEqual(len(app.dataframe), 2)
            for table in app.dataframe:
                self.assertEqual(len(table.value), 10)
                self.assertEqual(table.value["Rank"].tolist(), list(range(1, 11)))

    def test_adjusted_result_view(self):
        with tempfile.TemporaryDirectory() as directory:
            app = AppTest.from_file(str(copy_app(directory))).run()
            click_button(app, "Enter dashboard")
            click_button(app, "Host game")
            app.multiselect[0].set_value(["My profile"]).run()
            click_button(app, "Continue")
            app.number_input[0].set_value(110).run()
            click_button(app, "Calculate")
            click_button(app, "Divide proportionally")
            self.assertFalse(app.exception)
            self.assertTrue(any(item.value == "Adjusted Result" for item in app.subheader))
            self.assertEqual(app.dataframe[0].value["Final P/L"].tolist(), [0])
            click_button(app, "Back to Original Result")
            self.assertTrue(any(item.value == "Result" for item in app.subheader))
            click_button(app, "Edit game")
            self.assertFalse(app.exception)
            self.assertEqual(app.number_input[0].value, 110)

    def test_monthly_leaderboard_only_includes_players_with_sessions(self):
        with tempfile.TemporaryDirectory() as directory:
            app_path = copy_app(directory)
            app = AppTest.from_file(str(app_path)).run()
            click_button(app, "Enter dashboard")
            today = datetime.now(ZoneInfo("Asia/Kuala_Lumpur")).date()
            previous_month = today.replace(day=1) - timedelta(days=1)
            with closing(sqlite3.connect(app_path.with_name("poker_stats.db"))) as connection:
                connection.executemany("INSERT INTO profiles (name) VALUES (?)", [("XB",), ("Alex",)])
                ids = dict(connection.execute("SELECT name, id FROM profiles"))
                connection.executemany(
                    "INSERT INTO sessions (session_date, profit_cents, notes, profile_id) VALUES (?, ?, '', ?) ",
                    [(previous_month.isoformat(), 5000, ids["XB"]),
                     (today.isoformat(), 0, ids["Alex"])],
                )
                connection.commit()
            st.cache_data.clear()
            app.run()
            click_button(app, "Leaderboard")
            self.assertFalse(app.exception)
            self.assertTrue(any(item.value == f"{today:%B} leaderboard" for item in app.subheader))
            self.assertIn("XB", app.dataframe[0].value["Profile"].tolist())
            self.assertEqual(app.dataframe[1].value["Profile"].tolist(), ["Alex"])
            self.assertEqual(app.dataframe[1].value["Rank"].tolist(), [1])

    def test_native_play(self):
        with tempfile.TemporaryDirectory() as directory:
            app = AppTest.from_file(str(copy_app(directory))).run()
            click_button(app, "Enter dashboard")
            self.assertEqual(app.title[0].value, "Play")
            click_button(app, "Host game")
            app.multiselect[0].set_value(["My profile"]).run()
            click_button(app, "Continue")
            app.number_input[0].set_value(90)
            next(widget for widget in app.number_input if widget.label == "House rake (chips)").set_value(10).run()
            self.assertFalse(app.exception)
            click_button(app, "Calculate")
            self.assertTrue(any("✓ BALANCED" in item.value for item in app.markdown))
            click_button(app, "End Game")
            self.assertFalse(app.exception)
            with closing(sqlite3.connect(Path(directory) / "poker_stats.db")) as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM games").fetchone()[0], 1)
                self.assertEqual(connection.execute("SELECT rake_cents FROM games").fetchone()[0], 500)

    def test_saved_buyins_resume_after_navigation_and_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            app_path = copy_app(directory)
            app = AppTest.from_file(str(app_path)).run()
            click_button(app, "Enter dashboard")
            click_button(app, "Host game")
            app.radio[0].set_value(4).run()
            app.multiselect[0].set_value(["My profile"]).run()
            click_button(app, "Continue")
            click_button(app, "+")
            app.number_input[0].set_value(180)
            app.number_input[1].set_value(8).run()
            click_button(app, "Sessions")
            click_button(app, "Play")
            click_button(app, "Host game")
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["native_buyins"], {"My profile": 50.0})
            self.assertEqual(app.session_state["native_divisor"], 4)
            self.assertEqual(app.number_input[0].value, 180)
            self.assertEqual(app.number_input[1].value, 8)

            reloaded = AppTest.from_file(str(app_path)).run()
            click_button(reloaded, "Enter dashboard")
            click_button(reloaded, "Host game")
            self.assertFalse(reloaded.exception)
            self.assertEqual(reloaded.session_state["native_buyins"], {"My profile": 50.0})
            self.assertEqual(reloaded.number_input[0].value, 180)

    def test_remove_player_preserves_other_chip_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            app_path = copy_app(directory)
            app = AppTest.from_file(str(app_path)).run()
            click_button(app, "Enter dashboard")
            with closing(sqlite3.connect(app_path.with_name("poker_stats.db"))) as connection:
                connection.execute("INSERT INTO profiles (name) VALUES ('Alex')")
                connection.commit()
            st.cache_data.clear()
            app.run()
            click_button(app, "Host game")
            app.multiselect[0].set_value(["My profile", "Alex"]).run()
            click_button(app, "Continue")
            app.number_input[0].set_value(40)
            app.number_input[1].set_value(60).run()
            click_button(app, "Remove player")
            self.assertEqual(len([button for button in app.button if button.label == "Remove player"]), 1)
            self.assertTrue(any(button.label == "Confirm removal" for button in app.button))
            click_button(app, "Cancel")
            self.assertFalse(any(button.label == "Confirm removal" for button in app.button))
            self.assertEqual(len([button for button in app.button if button.label == "Remove player"]), 2)
            click_button(app, "Remove player")
            click_button(app, "Confirm removal")
            self.assertFalse(app.exception)
            self.assertEqual(app.number_input[0].value, 60)
            self.assertEqual(len([button for button in app.button if button.label == "Remove player"]), 1)

    def test_profiles_and_leaderboard(self):
        with tempfile.TemporaryDirectory() as directory:
            app_path = copy_app(directory)
            app = AppTest.from_file(str(app_path)).run()
            click_button(app, "Enter dashboard")
            with closing(sqlite3.connect(app_path.with_name("poker_stats.db"))) as connection:
                connection.execute("INSERT INTO profiles (name) VALUES ('Alex')")
                connection.commit()
            st.cache_data.clear()
            app.run()
            self.assertFalse(any(widget.label == "Find profile" for widget in app.text_input))
            next(widget for widget in app.selectbox if widget.label == "Profile").select("Alex").run()
            self.assertFalse(app.exception)
            click_button(app, "My profile")
            self.assertFalse(app.exception)
            click_button(app, "Leaderboard")
            self.assertIn("Alex", app.dataframe[0].value["Profile"].tolist())

    def test_add_edit_delete(self):
        with tempfile.TemporaryDirectory() as directory:
            app_path = copy_app(directory)
            database = app_path.with_name("poker_stats.db")
            app = AppTest.from_file(str(app_path)).run()
            self.assertFalse(app.exception)
            click_button(app, "Enter dashboard")
            click_button(app, "Poker stats")
            self.assertFalse(app.exception)

            next(widget for widget in app.text_input if widget.label == "Admin use only").set_value("300300").run()
            app.number_input[0].set_value(99.0)
            click_button(app, "Reset")
            self.assertEqual(app.number_input[0].value, 0.0)
            with closing(sqlite3.connect(database)) as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 0)

            app.number_input[0].set_value(25.50)
            click_button(app, "Save session")
            self.assertFalse(app.exception)

            app.number_input[1].set_value(-12.25)
            next(widget for widget in app.text_input if widget.label == "Edit notes").set_value("Corrected")
            click_button(app, "Save changes")
            self.assertFalse(app.exception)
            with closing(sqlite3.connect(database)) as connection:
                row = connection.execute("SELECT profit_cents, notes FROM sessions").fetchone()
                self.assertEqual(row, (-1225, "Corrected"))

            self.assertTrue(next(button for button in app.button if button.label == "Delete session").disabled)
            app.checkbox[0].check().run()
            click_button(app, "Delete session")
            self.assertFalse(app.exception)
            with closing(sqlite3.connect(database)) as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
