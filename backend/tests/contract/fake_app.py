"""The real app, with a stand-in for Firebase. The contract tests start this one.

Everything else is real: routes, guards, moderation, database. Only the three functions that
call Google are replaced, so the tests need no keys and create no real accounts.
"""

from app.auth import firebase
from app.errors import AppError

ADMIN = {"uid": "uid-admin", "email": "admin@example.com", "name": "Admin", "role": "admin"}
GOOGLE = {"uid": "uid-google", "email": "google@example.com", "name": "Meera"}
RUDE = {"uid": "uid-rude", "email": "rude@example.com", "name": "1d10t"}

accounts: dict[str, dict] = {}  # email: {"password": ..., "claims": ...}
# These people never used our signup, as after "Continue with Google"
tokens: dict[str, dict] = {"admin-token": ADMIN, "google-token": GOOGLE, "rude-token": RUDE}


async def create_account(email: str, password: str, name: str) -> str:
    if email in accounts:
        raise AppError(409, "EMAIL_TAKEN", "This email already has an account.")
    uid = f"uid-{len(accounts)}"
    claims = {"uid": uid, "email": email, "name": name}
    accounts[email] = {"password": password, "claims": claims}
    return uid


async def sign_in(email: str, password: str) -> str:
    account = accounts.get(email)
    if account is None or account["password"] != password:
        raise AppError(401, "WRONG_CREDENTIALS", "Wrong email or password.")
    token = f"token-{account['claims']['uid']}"
    tokens[token] = account["claims"]
    return token


async def read_token(token: str) -> dict:
    if token not in tokens:
        raise AppError(401, "NOT_LOGGED_IN", "Please log in again.")
    return tokens[token]


firebase.create_account = create_account
firebase.sign_in = sign_in
firebase.read_token = read_token

from app.main import app  # noqa: F401 - after the replacements
