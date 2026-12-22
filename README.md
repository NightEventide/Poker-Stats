# Poker Stats

Track poker session results in a local Streamlit dashboard. Sessions are saved in `poker_stats.db` beside the app.

## Run in VS Code

Install Python from https://www.python.org/downloads/ if it is not installed, then restart VS Code. Open the project folder and its terminal.

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run "Poker Stats.py"
```

If your installation uses `py` instead of `python`, use `py -m venv .venv` for the second command.

The dashboard opens in your browser. Enter the net result for each session and save it. The summary, graph and history update automatically.
