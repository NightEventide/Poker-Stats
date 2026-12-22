import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from streamlit.testing.v1 import AppTest


def click_button(app, label):
    next(button for button in app.button if button.label == label).click().run()


def copy_app(directory):
    root = Path(__file__).parent
    app_path = Path(directory) / "Poker Stats.py"
    shutil.copyfile(root / "Poker Stats.py", app_path)
    shutil.copytree(root / "calculator_bridge", Path(directory) / "calculator_bridge")
    shutil.copytree(root / "poker_calculator", Path(directory) / "poker_calculator")
    return app_path


class SessionEditingTest(unittest.TestCase):
    def test_profiles_and_leaderboard(self):
        with tempfile.TemporaryDirectory() as directory:
            app_path = copy_app(directory)
            app = AppTest.from_file(str(app_path)).run()
            click_button(app, "Enter dashboard")
            with closing(sqlite3.connect(app_path.with_name("poker_stats.db"))) as connection:
                connection.execute("INSERT INTO profiles (name) VALUES ('Alex')")
                connection.commit()
            app.run()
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
            self.assertFalse(app.exception)

            next(widget for widget in app.text_input if widget.label == "Enter secret name to edit sessions").set_value("Sean").run()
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
