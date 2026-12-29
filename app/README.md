# Longest 30 ratings app

Run the app from the repository root using the existing virtual environment.

```bash
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app/main.py
```

The app opens on Home. Guests can choose **Dashboard** or **Rate Players**. For local runs, supply credentials in the shell environment or the existing ignored `environment/.env` file.

## Deployment Secrets

In Streamlit Community Cloud, enter these top-level values in **Advanced Settings → Secrets**. Replace the placeholders there. Streamlit exports top-level values to the app's environment, which takes precedence over `environment/.env`.

```toml
SUPABASE_URL = "https://<project-ref>.supabase.co"
SUPABASE_SECRET_KEY = "<server-side Supabase secret key>"
APP_ADMIN_PASSWORD = "<admin password>"
```

Keep actual values in the deployment settings. Both `.streamlit/secrets.toml` and `environment/.env` are ignored by Git for local use.

## Dashboard Data

The Dashboard reconciles dated imports with scraped kickoffs for the same opponent when staging confirms a single timed match that day. It shows the scraped score and keeps the original fixture keys available to link player history. Team Record uses completed matches with usable scores and awards 2 points for a win, 1 for a draw, and 0 for a loss. Its “No App” column uses matches with lineup data where the selected player has no recorded appearance. Player Form shows a five-match rolling average and leaves unknown contributions blank.

## Enable match forms

Run [the revised setup SQL](../supabaseSchema/20261229165913_ratings_staging.sql) once in the existing project's Supabase SQL Editor. It expects the original names-only staging tables to be empty and installs without clearing any data. It adds one active-match row, the future vote archive, and functions and triggers restricted to the server role. Only the fact table gains a new column (`snapshotId`).

1. Sign in as admin. On **Match Info**, choose the fixture and an existing season. Select participants by name and enter spectators, goals and assists. Use **Add a Player** for a name missing from the list.
2. Choose **Load Match and Open Ratings**. Confirm the staging reset if a match is active. The app clears both staging tables, saves the new roster, and opens ratings in one operation. Reloading the same fixture also clears its active ballots.
3. Guests select their name for the active fixture and rate each player who played from 1 to 10. Self-rating is included for a played rater. Spectators can submit ballots. The submitted name disappears from the ordinary dropdown.
4. To replace a ballot, choose the submitted name under **Redo a Ballot** and confirm. This physically removes only that person's scores from the active staging table. The previous scores remain in `public."app.RatingsArchive"`, marked as redone. Submit the replacement from **New Ballot**.

The fact table is append-only. Match load publishes the admin's appearance, goal and assist stats so they survive even if nobody votes. Each ballot insert appends one full fact snapshot and archives the individual scores in the same transaction. Redo appends revised averages. The app reads `public."app.MatchHistoryCurrent"`, which shows each fixture's latest snapshot alongside the unsuperseded imported history. Use that view for totals so snapshots do not double-count a match. `dim.Season` and `dim.Metrics` are managed manually. Archive entries are only collected from future submissions.

## Local refresh

The admin **Refresh Data** view runs the existing scraper in the local app's Python environment. Division and Fixtures refresh independently. The refresh timestamps show successful runs since the Streamlit server started. Fixture promotion continues to use the existing Supabase trigger.

```bash
.venv/bin/python scripts/load_supabase.py --table division --dry-run
.venv/bin/python scripts/load_supabase.py --table fixtures --dry-run
```

The default server address is loopback. Guest access within a running app needs no player account. Sharing the app with players off this machine requires choosing a deployment and access route.
