"""Run from a scheduler with BACKUP_DATABASE_URL and a protected BACKUP_DIR."""
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from psycopg.conninfo import conninfo_to_dict


def backup():
    directory = Path(os.environ["BACKUP_DIR"])
    if not directory.is_absolute() or not directory.is_dir():
        raise ValueError("BACKUP_DIR must be an existing absolute directory")
    settings = conninfo_to_dict(os.environ["BACKUP_DATABASE_URL"])
    if not settings.get("host") or not settings.get("dbname"):
        raise ValueError("Explicit database and host are required")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    for key, value in settings.items():
        env["PGDATABASE" if key == "dbname" else "PG" + key.upper()] = str(value)
    env.pop("BACKUP_DATABASE_URL", None)
    env.pop("DATABASE_URL", None)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    final = directory / f"gitaudit-{stamp}.dump"
    with tempfile.TemporaryDirectory(dir=directory) as work:
        dump = Path(work) / "database.dump"
        subprocess.run(["pg_dump", "--no-password", "--format=custom", "--file", str(dump)],
                       check=True, env=env)
        subprocess.run(["pg_restore", "--list", str(dump)], check=True, env=env, stdout=subprocess.DEVNULL)
        dump.rename(final)
    return final


if __name__ == "__main__":
    print(backup())
