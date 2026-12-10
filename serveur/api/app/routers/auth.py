"""Connexion en deux étapes : mot de passe, puis code TOTP."""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..config import get_settings
from ..db import get_db, utcnow
from ..deps import (clear_session_cookie, csrf_guard, current_user, load_session, set_session_cookie)
from ..models import User, UserSession
from ..security import (check_totp, decrypt, encrypt, hash_password, new_session_token, new_totp_secret,
                        password_problems, totp_uri, verify_password)

router = APIRouter(prefix="/auth", tags=["connexion"], dependencies=[Depends(csrf_guard)])
GENERIC = "identifiants incorrects"


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)


class CodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=6)


def _new_session(db: Session, user: User, request: Request, response: Response, mfa_ok: bool) -> None:
    token, digest = new_session_token()
    now = utcnow()
    db.add(UserSession(id=digest, user_id=user.id, mfa_ok=mfa_ok, created_at=now, last_seen_at=now,
                       expires_at=now + timedelta(hours=get_settings().session_max_hours),
                       ip=request.client.host if request.client else None,
                       user_agent=(request.headers.get("user-agent") or "")[:255]))
    set_session_cookie(response, token)


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    s = get_settings()
    now = utcnow()
    user = db.execute(select(User).where(User.email == body.email.strip().lower())).scalar_one_or_none()
    if user and user.locked_until and user.locked_until > now:
        audit.record(db, "connexion_refusee", actor_label=body.email[:120], details={"motif": "compte verrouillé"})
        db.commit()
        raise HTTPException(status.HTTP_423_LOCKED, "compte verrouillé temporairement")
    ok = verify_password(user.password_hash if user else None, body.password)
    if not ok or not user.active:
        if user:
            user.failed_logins += 1
            if user.failed_logins >= s.max_failed_logins:
                user.locked_until, user.failed_logins = now + timedelta(minutes=s.lock_minutes), 0
                audit.record(db, "compte_verrouille", actor_label=user.full_name)
        audit.record(db, "connexion_echec", actor_label=body.email[:120])
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, GENERIC)
    user.failed_logins = 0
    _new_session(db, user, request, response, mfa_ok=False)
    db.commit()
    return {"mfa_enrolled": user.mfa_enabled}


@router.post("/mfa/setup")
def mfa_setup(sess: UserSession = Depends(load_session), db: Session = Depends(get_db)):
    """Premier login : on génère le secret et on renvoie l'URI à scanner (QR code côté site)."""
    user = sess.user
    if user.mfa_enabled:
        raise HTTPException(status.HTTP_409_CONFLICT, "second facteur déjà configuré")
    secret = new_totp_secret()
    user.totp_secret_enc = encrypt(secret)
    db.commit()
    return {"otpauth_uri": totp_uri(secret, user.email)}


@router.post("/mfa/verify")
def mfa_verify(body: CodeIn, request: Request, response: Response,
               sess: UserSession = Depends(load_session), db: Session = Depends(get_db)):
    user = sess.user
    if not user.totp_secret_enc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "second facteur non configuré")
    step = check_totp(decrypt(user.totp_secret_enc), body.code, user.last_totp_step)
    if step is None:
        user.failed_logins += 1
        s = get_settings()
        if user.failed_logins >= s.max_failed_logins:
            user.locked_until, user.failed_logins = utcnow() + timedelta(minutes=s.lock_minutes), 0
            sess.revoked = True
            audit.record(db, "compte_verrouille", actor=user)
        audit.record(db, "mfa_echec", actor=user)
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "code incorrect")
    first_time = not user.mfa_enabled
    user.mfa_enabled, user.last_totp_step, user.failed_logins = True, step, 0
    # Nouvelle session après l'authentification complète : l'ancien jeton ne vaut plus rien (fixation).
    sess.revoked = True
    _new_session(db, user, request, response, mfa_ok=True)
    audit.record(db, "connexion", actor=user, details={"mfa_active": first_time})
    db.commit()
    return {"user": {"id": user.id, "full_name": user.full_name, "role": user.role},
            "must_change_password": bool(user.must_change_password)}


@router.post("/logout")
def logout(response: Response, sess: UserSession = Depends(load_session), db: Session = Depends(get_db)):
    sess.revoked = True
    audit.record(db, "deconnexion", actor=sess.user)
    db.commit()
    clear_session_cookie(response)
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role,
            "available": user.available, "must_change_password": bool(user.must_change_password)}


class PasswordIn(BaseModel):
    current_password: str = Field(max_length=256)
    new_password: str = Field(max_length=256)


@router.post("/password")
def change_password(body: PasswordIn, sess: UserSession = Depends(load_session), user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    if not verify_password(user.password_hash, body.current_password):
        audit.record(db, "mot_de_passe_echec", actor=user)
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "mot de passe actuel incorrect")
    problems = password_problems(body.new_password)
    if body.new_password == body.current_password:
        problems.append("différent du mot de passe actuel")
    if problems:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Mot de passe trop faible : " + ", ".join(problems) + ".")
    user.password_hash, user.must_change_password = hash_password(body.new_password), False
    # Les autres sessions ouvertes avec l'ancien mot de passe sont fermées.
    for other in db.execute(select(UserSession).where(UserSession.user_id == user.id,
                                                      UserSession.id != sess.id)).scalars():
        other.revoked = True
    audit.record(db, "mot_de_passe_change", actor=user)
    db.commit()
    return {"ok": True}
