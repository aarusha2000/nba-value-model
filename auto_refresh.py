"""
Refresh the player values from start to finish, with no clicking.

    python auto_refresh.py              do it now
    python auto_refresh.py --schedule   also do it every week while this Mac is on
    python auto_refresh.py --stop       turn the weekly schedule off

Steps: pull this season's stats from NBA.com, upload them to Databricks, run the
14_refresh notebook there, check the new site data, and push it to GitHub.
This has to start from a home computer because NBA.com blocks cloud servers.

If any step fails, nothing gets pushed and the site stays as it is.
"""

import json
import os
import plistlib
import re
import signal
import subprocess
import sys
import traceback
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "docs" / "data.json"
SETTINGS = Path.home() / ".tipoff.json"                       # Databricks address and last refresh, kept off GitHub
AGENT = Path.home() / "Library" / "LaunchAgents" / "com.tipoff.refresh.plist"
LOG = Path.home() / "Library" / "Logs" / "tipoff-refresh.log"
VOLUME = "/Volumes/workspace/nba/raw"
DAYS_BETWEEN = 7


def settings(**changes):
    saved = json.loads(SETTINGS.read_text()) if SETTINGS.exists() else {}
    if changes:
        saved.update(changes)
        SETTINGS.write_text(json.dumps(saved))
    return saved


def git(*args):
    done = subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"git {args[0]} failed: {done.stderr.strip() or done.stdout.strip()}")
    return done.stdout.strip()


def connect():
    """Log in to Databricks. The first time, a browser window opens."""
    from databricks.sdk import WorkspaceClient

    host = settings().get("host")
    if not host:
        typed = input("Paste your Databricks address from the browser: ").strip()
        found = re.match(r"(?:https://)?([\w.-]+\.databricks\.com)", typed)
        if not found:
            raise RuntimeError("That doesn't look like a Databricks address. It should contain databricks.com")
        host = settings(host="https://" + found[1])["host"]
    w = WorkspaceClient(host=host, auth_type="external-browser")
    print("logged in to Databricks as", w.current_user.me().user_name)
    return w


def update_git_folder(w):
    """Find the project's Git folder in Databricks and bring it up to date with GitHub."""
    home = f"/Users/{w.current_user.me().user_name}"
    repo = next((r for r in w.repos.list(path_prefix=home) if (r.url or "").removesuffix(".git").endswith("/nba-value-model")), None)
    if repo is None:
        raise RuntimeError("Could not find the nba-value-model Git folder in Databricks")
    try:
        w.repos.update(repo.id, branch="main")
    except Exception as err:
        raise RuntimeError(f"Databricks could not pull from GitHub. Commit or discard the changes in the Git folder there, then rerun. ({err})")
    return repo.path


def run_notebook(w, folder):
    """Run 14_refresh in Databricks and wait for it. Returns the summary it prints."""
    from databricks.sdk.service.jobs import NotebookTask, SubmitTask

    waiting = w.jobs.submit(run_name="Tipoff refresh", tasks=[
        SubmitTask(task_key="refresh", notebook_task=NotebookTask(notebook_path=f"{folder}/14_refresh"))])
    print("running the notebooks in Databricks, this takes a while")
    try:
        run = waiting.result(timeout=timedelta(minutes=75))
    except Exception as err:
        page = w.jobs.get_run(waiting.run_id).run_page_url
        raise RuntimeError(f"The Databricks run failed ({err}). Details: {page}")
    return json.loads(w.jobs.get_run_output(run.tasks[0].run_id).notebook_output.result)


def check(new, old):
    """Refuse anything that looks broken before it reaches the site."""
    now = new["now"]
    problems = []
    if now != old["now"] or set(new["values"]) != set(old["values"]):
        problems.append("the seasons don't match")
    if len(new["seasons"][now]["teams"]) != 30:
        problems.append("there aren't 30 teams")
    if len(new["values"][now]) < 0.9 * len(old["values"][now]):
        problems.append(f"only {len(new['values'][now])} players have values, down from {len(old['values'][now])}")
    if new["updated"] < old.get("values_updated", old["updated"]):
        problems.append(f"the new data ends on {new['updated']}, before the old data")
    problems += [f"{part} is missing" for part in ("method", "role_stats", "vegas", "accuracy") if part not in new]
    if problems:
        raise RuntimeError("The new site data looks wrong: " + "; ".join(problems))


def refresh():
    from databricks.sdk.service.workspace import ExportFormat, ImportFormat

    import refresh_season

    w = connect()
    git("pull", "--ff-only")
    folder = update_git_folder(w)

    refresh_season.main()
    for name in refresh_season.FILES:
        with open(refresh_season.UPLOAD / f"{name}.csv", "rb") as file:
            w.files.upload(f"{VOLUME}/{name}.csv", file, overwrite=True)
        print("uploaded", name)

    remote = f"{folder}/docs/data.json"
    original = w.workspace.download(remote, format=ExportFormat.AUTO).read()
    try:
        summary = run_notebook(w, folder)
        fresh = w.workspace.download(remote, format=ExportFormat.AUTO).read()
    finally:                                                  # put the old file back so the Git folder has nothing to commit
        w.workspace.upload(remote, original, format=ImportFormat.AUTO, overwrite=True)

    new = json.loads(fresh)
    git("pull", "--ff-only")                                  # the daily update may have pushed while we waited
    check(new, json.loads(DATA.read_text()))
    DATA.write_bytes(fresh)
    if git("status", "--porcelain", "docs/data.json"):
        git("commit", "docs/data.json", "-m", f"Refresh player values through {new['updated']}")
        git("push")
    settings(last=str(date.today()))
    print("\nDONE. Player values now run through", new["updated"])
    print("most underpaid:", summary["underpaid"])
    print("most overpaid: ", summary["overpaid"])
    print(f"{summary['players']} players, {summary['new']} new, {summary['changed']} changed roles, ratings are v7: {summary['v7']}")


def notify(text):
    try:
        subprocess.run(["osascript", "-e", f'display notification "{text}" with title "Tipoff"'], capture_output=True)
    except OSError:
        pass                                                  # a missing pop-up shouldn't count as a failed refresh


def scheduled():
    """What the weekly schedule runs. It checks every day, so a week isn't lost if the Mac was off."""
    last = settings().get("last")
    if last and (date.today() - date.fromisoformat(last)).days < DAYS_BETWEEN:
        return
    print(f"\n===== {datetime.now():%Y-%m-%d %H:%M} =====")

    def too_long(*_):
        raise RuntimeError("Stopped after two hours. The Databricks login may need renewing.")
    signal.signal(signal.SIGALRM, too_long)
    signal.alarm(2 * 60 * 60)
    try:
        refresh()
        notify("Player values are up to date.")
    except (Exception, SystemExit) as err:
        traceback.print_exc()
        print("FAILED:", err)
        notify("The refresh failed. Run python auto_refresh.py to see why.")


def unload():
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(AGENT)], check=False, capture_output=True)


def schedule():
    AGENT.parent.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    AGENT.write_bytes(plistlib.dumps({
        "Label": "com.tipoff.refresh",
        "ProgramArguments": ["/usr/bin/caffeinate", "-i", sys.executable, "-u", str(HERE / "auto_refresh.py"), "--scheduled"],
        "WorkingDirectory": str(HERE),
        "StartCalendarInterval": {"Hour": 11, "Minute": 10},
        "EnvironmentVariables": {"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"},
        "StandardOutPath": str(LOG),
        "StandardErrorPath": str(LOG),
    }))
    unload()
    subprocess.run(["launchctl", "bootstrap", f"gui/{os.getuid()}", str(AGENT)], check=True)
    print(f"Scheduled. It checks at 11:10 AM each day and refreshes every {DAYS_BETWEEN} days. Log: {LOG}")


if __name__ == "__main__":
    os.chdir(HERE)
    option = sys.argv[1] if len(sys.argv) > 1 else ""
    if option == "--scheduled":
        scheduled()
    elif option == "--stop":
        unload()
        AGENT.unlink(missing_ok=True)
        print("The weekly refresh is off.")
    elif option in ("", "--schedule"):
        try:
            refresh()
        except (RuntimeError, SystemExit) as err:
            sys.exit(f"\nSTOPPED: {err}\nNothing was pushed. The site is unchanged.")
        if option == "--schedule":
            schedule()
    else:
        sys.exit(__doc__)
