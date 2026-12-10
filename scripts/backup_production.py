"""Back up the production PostgreSQL database and persistent app files."""

from datetime import datetime, timezone
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
COMPOSE = [
    "docker", "compose", "--env-file", ".env.production", "-f", "docker-compose.prod.yml"
]


def main() -> None:
    if not (ROOT / ".env.production").is_file():
        raise SystemExit("Missing .env.production; run this script from a configured deployment checkout.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = ROOT / "backups" / stamp
    destination.mkdir(parents=True, exist_ok=False)

    with (destination / "careerpilot.sql").open("wb") as output:
        subprocess.run(
            COMPOSE + ["exec", "-T", "db", "pg_dump", "-U", "careerpilot", "-d", "careerpilot"],
            cwd=ROOT, stdout=output, check=True,
        )
    with (destination / "careerpilot-files.tar.gz").open("wb") as output:
        subprocess.run(
            COMPOSE + ["exec", "-T", "api", "tar", "-czf", "-", "-C", "/app",
                       "uploads", "generated_documents", "vector_store"],
            cwd=ROOT, stdout=output, check=True,
        )
    print(f"Backup created: {destination}")


if __name__ == "__main__":
    main()
