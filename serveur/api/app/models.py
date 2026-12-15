"""Tables de Vigie."""
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base, utcnow


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(10))  # medecin | admin
    password_hash: Mapped[str] = mapped_column(String(255))
    totp_secret_enc: Mapped[Optional[str]] = mapped_column(Text)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    available: Mapped[bool] = mapped_column(Boolean, default=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime)
    last_totp_step: Mapped[Optional[int]] = mapped_column(Integer)  # anti-rejeu du code MFA
    must_change_password: Mapped[Optional[bool]] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class UserSession(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # SHA-256 du jeton, jamais le jeton
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    mfa_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    ip: Mapped[Optional[str]] = mapped_column(String(45))
    user_agent: Mapped[Optional[str]] = mapped_column(String(255))
    user: Mapped[User] = relationship()


class Holter(Base):
    __tablename__ = "holters"
    id: Mapped[int] = mapped_column(primary_key=True)
    dev_eui: Mapped[str] = mapped_column(String(16), unique=True)
    ttn_device_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    label: Mapped[str] = mapped_column(String(64))
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class Patient(Base):
    __tablename__ = "patients"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)  # pseudonyme affiché
    display_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[Optional[str]] = mapped_column(String(32))
    photo_path: Mapped[Optional[str]] = mapped_column(String(255))
    holter_id: Mapped[Optional[int]] = mapped_column(ForeignKey("holters.id"), unique=True)
    referent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    thr_low: Mapped[int] = mapped_column(Integer, default=50)
    thr_high: Mapped[int] = mapped_column(Integer, default=120)
    thr_version: Mapped[int] = mapped_column(Integer, default=1)
    thr_state: Mapped[str] = mapped_column(String(12), default="applied")  # applied | pending
    interval_min: Mapped[int] = mapped_column(Integer, default=10)
    reinforced_until: Mapped[Optional[datetime]] = mapped_column(DateTime)
    rhythm_state: Mapped[Optional[str]] = mapped_column(String(12), default="applied")  # applied | pending
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    holter: Mapped[Optional[Holter]] = relationship()
    referent: Mapped[Optional[User]] = relationship()


class Uplink(Base):
    __tablename__ = "uplinks"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[Optional[int]] = mapped_column(ForeignKey("patients.id"), index=True)
    holter_id: Mapped[int] = mapped_column(ForeignKey("holters.id"))
    received_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    f_cnt: Mapped[Optional[int]] = mapped_column(Integer)
    msg_type: Mapped[str] = mapped_column(String(12))
    hr_mean: Mapped[Optional[int]] = mapped_column(Integer)
    hr_min: Mapped[Optional[int]] = mapped_column(Integer)
    hr_max: Mapped[Optional[int]] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(16))
    irregular: Mapped[bool] = mapped_column(Boolean, default=False)
    pause: Mapped[bool] = mapped_column(Boolean, default=False)
    thr_version: Mapped[Optional[int]] = mapped_column(Integer)
    quality: Mapped[Optional[int]] = mapped_column(Integer)
    rssi: Mapped[Optional[float]] = mapped_column(Float)
    snr: Mapped[Optional[float]] = mapped_column(Float)
    gateway_id: Mapped[Optional[str]] = mapped_column(String(64))
    raw: Mapped[str] = mapped_column(String(64))


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    kind: Mapped[str] = mapped_column(String(24))       # fc_basse | fc_haute | perte_signal | electrodes | reglage_non_applique
    severity: Mapped[str] = mapped_column(String(12))   # critique | importante | info
    status: Mapped[str] = mapped_column(String(12), default="ouverte")  # ouverte | acquittee | close
    started_at: Mapped[datetime] = mapped_column(DateTime)
    value: Mapped[Optional[int]] = mapped_column(Integer)
    limit: Mapped[Optional[int]] = mapped_column(Integer)
    escalate_at: Mapped[Optional[datetime]] = mapped_column(DateTime, index=True)
    escalated_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime)  # retour dans les limites
    ack_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    ack_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    ack_note: Mapped[Optional[str]] = mapped_column(String(500))
    ack_outcome: Mapped[Optional[str]] = mapped_column(String(24))  # conduite tenue
    last_notified_at: Mapped[Optional[datetime]] = mapped_column(DateTime)  # dernier mail envoyé pour cette alerte
    mail_failed: Mapped[Optional[bool]] = mapped_column(Boolean, default=False)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    patient: Mapped[Patient] = relationship()


class Downlink(Base):
    __tablename__ = "downlinks"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    kind: Mapped[str] = mapped_column(String(12))  # limites | rythme
    port: Mapped[int] = mapped_column(Integer)
    payload_hex: Mapped[str] = mapped_column(String(32))
    version: Mapped[Optional[int]] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(12), default="a_pousser")  # a_pousser | poussee | confirmee | abandonnee
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    requested_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    requested_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    pushed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class Transfer(Base):
    __tablename__ = "transfers"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"))
    from_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    to_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(12), default="demande")  # demande | acceptee | refusee
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    answered_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class AuditEntry(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime, index=True)
    actor_id: Mapped[Optional[int]] = mapped_column(Integer)  # pas de clé étrangère : le journal survit aux comptes
    actor_label: Mapped[str] = mapped_column(String(120))
    patient_id: Mapped[Optional[int]] = mapped_column(Integer, index=True)
    event: Mapped[str] = mapped_column(String(40), index=True)
    details: Mapped[str] = mapped_column(Text)  # JSON canonique
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64), unique=True)
