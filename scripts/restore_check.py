"""Restore a CareerPilot backup into an isolated Compose project for validation."""

import argparse
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import time


ROOT = Path(__file__).resolve().parents[1]
PROJECT = "careerpilot-restore-check"
COMPOSE = [
    "docker", "compose", "--project-name", PROJECT, "--env-file", ".env.production",
    "-f", "docker-compose.prod.yml",
]


def run(args: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=ROOT, check=True, **kwargs)


def validate_archive(path: Path) -> None:
    required = {"uploads", "generated_documents", "vector_store"}
    with tarfile.open(path, "r:gz") as archive:
        members = archive.getmembers()
        roots: set[str] = set()
        for member in members:
            name = PurePosixPath(member.name)
            if name.is_absolute() or ".." in name.parts or member.issym() or member.islnk():
                raise SystemExit(f"Unsafe path in files backup: {member.name}")
            if name.parts:
                roots.add(name.parts[0])
        missing = required - roots
        if missing:
            raise SystemExit(f"Files backup is missing expected directories: {', '.join(sorted(missing))}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup_directory", type=Path, help="Directory created by backup_production.py")
    args = parser.parse_args()
    backup = args.backup_directory.resolve()
    sql_file = backup / "careerpilot.sql"
    files_file = backup / "careerpilot-files.tar.gz"
    if not (ROOT / ".env.production").is_file():
        raise SystemExit("Missing .env.production")
    if not sql_file.is_file() or sql_file.stat().st_size == 0:
        raise SystemExit("Missing or empty careerpilot.sql backup")
    validate_archive(files_file)

    run(COMPOSE + ["up", "-d", "db"])
    for _ in range(45):
        ready = subprocess.run(
            COMPOSE + ["exec", "-T", "db", "pg_isready", "-U", "careerpilot", "-d", "careerpilot"],
            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if ready.returncode == 0:
            break
        time.sleep(2)
    else:
        raise SystemExit("Isolated PostgreSQL did not become ready")

    with sql_file.open("rb") as source:
        run(COMPOSE + ["exec", "-T", "db", "psql", "-v", "ON_ERROR_STOP=1",
                       "-U", "careerpilot", "-d", "careerpilot"], stdin=source,
            stdout=subprocess.DEVNULL)
    with files_file.open("rb") as source:
        run(COMPOSE + ["run", "--build", "--rm", "--no-deps", "-T", "api",
                       "tar", "-xzf", "-", "-C", "/app"], stdin=source)

    run(COMPOSE + ["exec", "-T", "db", "psql", "-v", "ON_ERROR_STOP=1", "-U", "careerpilot",
                   "-d", "careerpilot", "-c", "SELECT version_num FROM alembic_version;"])
    run(COMPOSE + ["run", "--rm", "--no-deps", "-T", "api", "sh", "-c",
                   "for d in uploads generated_documents vector_store; do test -d /app/$d || exit 1; done"])
    print(f"Restore check passed in isolated Compose project '{PROJECT}'.")
    print("Inspect the isolated data, then remove it with:")
    print("docker compose --project-name careerpilot-restore-check --env-file .env.production "
          "-f docker-compose.prod.yml down -v")


if __name__ == "__main__":
    main()
