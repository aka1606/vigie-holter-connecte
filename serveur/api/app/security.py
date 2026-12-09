"""Mots de passe, MFA (TOTP), jetons de session et chiffrement du secret MFA."""
import hashlib
import hmac
import secrets
import time

import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from cryptography.fernet import Fernet

from .config import get_settings

_ph = PasswordHasher()  # argon2id, paramètres par défaut de la bibliothèque (RFC 9106)
# Hachage factice : on vérifie quand même un mot de passe si le compte n'existe pas,
# pour que le temps de réponse ne révèle pas quels e-mails sont inscrits.
_DUMMY_HASH = _ph.hash("compte-inexistant")


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    try:
        return _ph.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def password_problems(password: str) -> list[str]:
    """Règles simples, alignées sur les recommandations ANSSI pour un compte sensible."""
    problems = []
    if len(password) < 12:
        problems.append("12 caractères minimum")
    classes = sum([any(c.islower() for c in password), any(c.isupper() for c in password),
                   any(c.isdigit() for c in password), any(not c.isalnum() for c in password)])
    if classes < 3:
        problems.append("au moins 3 types de caractères (minuscule, majuscule, chiffre, symbole)")
    return problems


def _fernet() -> Fernet:
    key = get_settings().data_key
    if not key:
        raise RuntimeError("VIGIE_DATA_KEY manquante : impossible de chiffrer le secret MFA")
    return Fernet(key.encode())


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()


def new_totp_secret() -> str:
    return pyotp.random_base32()


def totp_uri(secret: str, email: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name="Vigie")


def check_totp(secret: str, code: str, last_step: int | None) -> int | None:
    """Renvoie le pas de temps accepté, ou None. Refuse un code déjà utilisé (rejeu)."""
    if not code.isdigit() or len(code) != 6:
        return None
    totp = pyotp.TOTP(secret)
    now_step = int(time.time()) // 30
    for step in (now_step - 1, now_step, now_step + 1):  # tolérance d'un pas de 30 s
        if last_step is not None and step <= last_step:
            continue
        if hmac.compare_digest(totp.at(step * 30), code):
            return step
    return None


def new_session_token() -> tuple[str, str]:
    """Jeton envoyé au navigateur, et son empreinte stockée en base."""
    token = secrets.token_urlsafe(32)
    return token, token_digest(token)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def same_secret(a: str, b: str) -> bool:
    return bool(a) and bool(b) and hmac.compare_digest(a.encode(), b.encode())
