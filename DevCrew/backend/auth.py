import os

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth as firebase_auth

from . import store

bearer = HTTPBearer(auto_error=False)


def web_config():
    api_key = os.getenv("FIREBASE_WEB_API_KEY")
    project_id = os.getenv("FIREBASE_PROJECT_ID")
    app_id = os.getenv("FIREBASE_APP_ID")
    if not api_key or not project_id or not app_id:
        return None
    return {
        "apiKey": api_key,
        "authDomain": os.getenv("FIREBASE_AUTH_DOMAIN") or f"{project_id}.firebaseapp.com",
        "projectId": project_id,
        "appId": app_id,
    }


def require_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> dict[str, str]:
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Sign in is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if store.firebase_app is None:
        raise HTTPException(
            status_code=503,
            detail="Firebase Admin is not configured. Set Firebase service-account credentials.",
        )
    try:
        claims = firebase_auth.verify_id_token(
            credentials.credentials,
            app=store.firebase_app,
            check_revoked=True,
        )
    except (
        firebase_auth.InvalidIdTokenError,
        firebase_auth.UserDisabledError,
        firebase_auth.UserNotFoundError,
        ValueError,
    ) as exc:
        raise HTTPException(
            status_code=401,
            detail="The sign-in token is invalid or expired. Sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except firebase_auth.CertificateFetchError as exc:
        raise HTTPException(
            status_code=503,
            detail="Firebase could not verify the sign-in token. Try again shortly.",
        ) from exc

    uid = claims.get("uid")
    if not uid:
        raise HTTPException(status_code=401, detail="The sign-in token has no user ID.")
    return {"uid": uid, "email": claims.get("email") or ""}
