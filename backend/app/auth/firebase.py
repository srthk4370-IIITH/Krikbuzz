"""Every call to Firebase. PRD 14.

    uid = await create_account("rohan@example.com", "secret123", "Rohan")
    token = await sign_in("rohan@example.com", "secret123")    "eyJhbGciOi..."
    claims = await read_token(token)    {"uid": "x7Kp...", "email": "rohan@example.com",
                                         "name": "Rohan", ...}   and "role": "admin" for an admin

Firebase keeps the passwords. We never save or log one.

READ: the firebase-admin package can't "await". Called directly, it would stop the whole server
until Google answers, live balls included. asyncio.to_thread runs it in another thread.
"""

import asyncio
import json
import logging
from functools import cache

import firebase_admin
import httpx
from firebase_admin import auth, credentials, exceptions

from app.config import settings
from app.errors import AppError

log = logging.getLogger(__name__)

SECONDS = 5  # the longest we wait for Google
SIGN_IN = "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword"

# What Firebase answers when the email or the password is wrong
WRONG = {
    "INVALID_LOGIN_CREDENTIALS",
    "EMAIL_NOT_FOUND",
    "INVALID_PASSWORD",
    "INVALID_EMAIL",
    "USER_DISABLED",
}


def unavailable() -> AppError:
    return AppError(503, "AUTH_UNAVAILABLE", "Login doesn't work right now. Please try again.")


@cache  # connect once, at the first use, and then keep it
def get_app() -> firebase_admin.App:
    """Our connection to Firebase, with the service account from .env."""
    if not settings.firebase_credentials_json:
        log.error("FIREBASE_CREDENTIALS_JSON is missing in .env")
        raise unavailable()
    account = credentials.Certificate(json.loads(settings.firebase_credentials_json))
    return firebase_admin.initialize_app(account, {"httpTimeout": SECONDS})


def web_settings() -> dict:
    """What the website needs for "Continue with Google". Neither is a secret: every website with
    Firebase shows them. None: this server has no Firebase, and the website hides the button."""
    if not (settings.firebase_credentials_json and settings.firebase_web_api_key):
        return {"apiKey": None, "projectId": None}
    project = json.loads(settings.firebase_credentials_json)["project_id"]
    return {"apiKey": settings.firebase_web_api_key, "projectId": project}


async def create_account(email: str, password: str, name: str) -> str:
    """Make a new account and return its uid. 409 if the email is taken."""
    app = get_app()
    try:
        account = await asyncio.to_thread(
            auth.create_user, email=email, password=password, display_name=name, app=app
        )
    except auth.EmailAlreadyExistsError:
        raise AppError(409, "EMAIL_TAKEN", "This email already has an account.") from None
    except (ValueError, exceptions.InvalidArgumentError):
        raise AppError(400, "INVALID_INPUT", "Check the email and the password.") from None
    except exceptions.FirebaseError as error:
        log.error("Firebase signup failed", extra={"why": error.code})
        raise unavailable() from None
    return account.uid


async def sign_in(email: str, password: str) -> str:
    """Check the password and return a token, valid for one hour. 401 if it is wrong."""
    if not settings.firebase_web_api_key:
        log.error("FIREBASE_WEB_API_KEY is missing in .env")
        raise unavailable()
    try:
        async with httpx.AsyncClient(timeout=SECONDS) as client:
            reply = await client.post(
                SIGN_IN,
                params={"key": settings.firebase_web_api_key},
                json={"email": email, "password": password, "returnSecureToken": True},
            )
        data = reply.json()
        if reply.status_code == 200:
            return data["idToken"]
        # Such as "INVALID_PASSWORD", or "TOO_MANY_ATTEMPTS_TRY_LATER : Access to this..."
        problem = data["error"]["message"].split(" ")[0]
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        # Only the kind of error: its text could contain the address, with our key in it
        log.error("Firebase login failed", extra={"why": type(error).__name__})
        raise unavailable() from None

    if problem in WRONG:
        # One message for all of them. "No such email" would tell strangers who has an account
        raise AppError(401, "WRONG_CREDENTIALS", "Wrong email or password.")
    if problem == "TOO_MANY_ATTEMPTS_TRY_LATER":
        raise AppError(
            429, "TOO_FAST", "Too many attempts. Please try again later.", {"Retry-After": "60"}
        )
    log.error("Firebase login failed", extra={"why": problem})
    raise unavailable()


async def read_token(token: str) -> dict:
    """What the token says about its owner. 401 if it is fake or older than an hour.

    Google has signed it, and the package checks that signature. Nobody can write their own.
    """
    app = get_app()
    try:
        # A laptop clock that is slightly off must not refuse a brand new token: allow 10 s
        return await asyncio.to_thread(
            auth.verify_id_token, token, app=app, clock_skew_seconds=10
        )
    except (ValueError, auth.InvalidIdTokenError):
        raise AppError(401, "NOT_LOGGED_IN", "Please log in again.") from None
    except exceptions.FirebaseError as error:  # Google's public keys didn't load
        log.error("Firebase token check failed", extra={"why": error.code})
        raise unavailable() from None
