"""Configuration lue dans les variables d'environnement (préfixe VIGIE_)."""
import os
from dataclasses import dataclass
from functools import lru_cache


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, "1" if default else "0").lower() in ("1", "true", "yes")


@dataclass(frozen=True)
class Settings:
    database_url: str
    data_key: str              # clé Fernet pour les champs chiffrés (secret MFA)
    ingest_token: str          # jeton partagé avec Node-RED pour /internal
    nodered_downlink_url: str
    nodered_token: str
    public_url: str            # adresse du site, utilisée dans les mails
    smtp_host: str
    smtp_port: int
    mail_from: str
    garde_email: str
    cookie_secure: bool
    session_idle_minutes: int
    session_max_hours: int
    max_failed_logins: int
    lock_minutes: int
    escalation_minutes: int
    signal_loss_minutes: int
    downlink_retry_minutes: int
    jobs_enabled: bool
    dev: bool                  # mode développement local : /docs actif


@lru_cache
def get_settings() -> Settings:
    e = os.getenv
    return Settings(
        database_url=e("VIGIE_DATABASE_URL", "sqlite:///./vigie.db"),
        data_key=e("VIGIE_DATA_KEY", ""),
        ingest_token=e("VIGIE_INGEST_TOKEN", ""),
        nodered_downlink_url=e("VIGIE_NODERED_DOWNLINK_URL", "http://nodered:1880/vigie/downlink"),
        nodered_token=e("VIGIE_NODERED_TOKEN", ""),
        public_url=e("VIGIE_PUBLIC_URL", "https://localhost"),
        smtp_host=e("VIGIE_SMTP_HOST", "mailpit"),
        smtp_port=int(e("VIGIE_SMTP_PORT", "1025")),
        mail_from=e("VIGIE_MAIL_FROM", "vigie@hopital.test"),
        garde_email=e("VIGIE_GARDE_EMAIL", "garde@hopital.test"),
        cookie_secure=_bool("VIGIE_COOKIE_SECURE", True),
        session_idle_minutes=int(e("VIGIE_SESSION_IDLE_MINUTES", "30")),
        session_max_hours=int(e("VIGIE_SESSION_MAX_HOURS", "12")),
        max_failed_logins=int(e("VIGIE_MAX_FAILED_LOGINS", "5")),
        lock_minutes=int(e("VIGIE_LOCK_MINUTES", "15")),
        escalation_minutes=int(e("VIGIE_ESCALATION_MINUTES", "15")),
        signal_loss_minutes=int(e("VIGIE_SIGNAL_LOSS_MINUTES", "25")),
        downlink_retry_minutes=int(e("VIGIE_DOWNLINK_RETRY_MINUTES", "30")),
        jobs_enabled=_bool("VIGIE_JOBS_ENABLED", True),
        dev=_bool("VIGIE_DEV", False),
    )
