"""Dépendances communes : session, rôle, protection CSRF."""
from datetime import timedelta

from typing import Optional

from fastapi import Depends, Header, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db, utcnow
from .models import User, UserSession
from .security import token_digest


def cookie_name() -> str:
    # Le préfixe __Host- impose Secure, Path=/ et aucun domaine : le cookie ne fuit pas vers un sous-domaine.
    return "__Host-vigie" if get_settings().cookie_secure else "vigie_session"


def set_session_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(cookie_name(), token, httponly=True, secure=s.cookie_secure, samesite="strict",
                        path="/", max_age=s.session_max_hours * 3600)


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(cookie_name(), path="/")


def csrf_guard(request: Request, x_vigie: Optional[str] = Header(default=None, alias="X-Vigie")) -> None:
    """Toute requête qui modifie quelque chose doit porter un en-tête que seul notre site envoie.
    Un autre site ne peut pas l'ajouter sans pré-requête CORS, que l'API refuse."""
    if request.method not in ("GET", "HEAD", "OPTIONS") and x_vigie != "1":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "en-tête X-Vigie manquant")


def load_session(request: Request, db: Session = Depends(get_db)) -> UserSession:
    token = request.cookies.get(cookie_name())
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "non connecté")
    sess = db.get(UserSession, token_digest(token))
    now = utcnow()
    idle = timedelta(minutes=get_settings().session_idle_minutes)
    if (sess is None or sess.revoked or sess.expires_at <= now or now - sess.last_seen_at > idle
            or not sess.user.active):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "session expirée")
    sess.last_seen_at = now
    db.commit()
    return sess


PASSWORD_CHANGE_ALLOWED = ("/api/v1/auth/password", "/api/v1/auth/me", "/api/v1/auth/logout")


def current_user(request: Request, sess: UserSession = Depends(load_session), _=Depends(csrf_guard)) -> User:
    if not sess.mfa_ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "second facteur requis")
    if sess.user.must_change_password and request.url.path not in PASSWORD_CHANGE_ALLOWED:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "changement du mot de passe provisoire requis")
    return sess.user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "réservé à l'administrateur")
    return user


def require_medecin(user: User = Depends(current_user)) -> User:
    if user.role != "medecin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "réservé aux médecins")
    return user
