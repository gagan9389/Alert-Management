import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass
class DBConfig:
    host: str = os.getenv("DB_HOST", "localhost")
    port: int = int(os.getenv("DB_PORT", "3306"))
    user: str = os.getenv("DB_USER", "root")
    password: str = os.getenv("DB_PASSWORD", "")
    database: str = os.getenv("DB_NAME", "alert_monitor")
    source_databases_raw: str = os.getenv(
        "SOURCE_DATABASES",
        os.getenv("SOURCE_DB_NAME", "talabira_fire_and_smoke_detection:Fire & Smoke Detection"),
    )
    retention_hours: int = int(os.getenv("ALERT_RETENTION_HOURS", "24"))

    @classmethod
    def from_env(cls) -> "DBConfig":
        """Reload .env and return a fresh DBConfig instance."""
        load_dotenv(override=True)
        return cls(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "alert_monitor"),
            source_databases_raw=os.getenv(
                "SOURCE_DATABASES",
                os.getenv("SOURCE_DB_NAME", "talabira_fire_and_smoke_detection:Fire & Smoke Detection"),
            ),
            retention_hours=int(os.getenv("ALERT_RETENTION_HOURS", "24")),
        )

    def get_source_databases(self):
        """Return list of (db_name, app_name) tuples from SOURCE_DATABASES."""
        items = []
        for entry in self.source_databases_raw.split(","):
            entry = entry.strip()
            if not entry:
                continue
            if ":" in entry:
                db_name, app_name = entry.split(":", 1)
                items.append((db_name.strip(), app_name.strip()))
            else:
                items.append((entry, entry.replace("_", " ").title()))
        return items


SYNC_INTERVAL_MS: int = int(os.getenv("SYNC_INTERVAL_MS", "5000"))
ALERT_POPUP_SECONDS: int = int(os.getenv("ALERT_POPUP_SECONDS", "3"))
APP_VERSION: str = "Alert Monitor v1.0"
