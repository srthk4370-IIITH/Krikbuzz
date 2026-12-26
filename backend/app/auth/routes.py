"""Signup, login and "who am I". PRD 13.2 and 14.

    POST /api/auth/signup   { email, password, name }   201 { token, user }
    POST /api/auth/login    { email, password }         200 { token, user }
    GET  /api/me            with a token                200 { user }
    GET  /api/auth/google   everyone                    200 { apiKey, projectId }

"Continue with Google" happens in the browser: frontend/src/lib/google.ts. Then it asks /me with
Google's token, and find_user makes the user.

All calls to Firebase are in firebase.py. They raise the right AppError themselves (409 email
taken, 401 wrong password, 503 Firebase is down), so there is no try/except here.
"""

from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, StringConstraints

from app.auth import firebase
from app.auth.deps import Claims, CurrentUser, find_user
from app.chat import moderation
from app.errors import AppError
from app.models import User

router = APIRouter(prefix="/api")

# READ: these are checked before our function starts. Wrong: FastAPI answers 400.
# Firebase saves every email in lowercase, so we do too
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    ),
]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=40)]


class LoginBody(BaseModel):
    email: Email
    password: Annotated[str, StringConstraints(min_length=1, max_length=1000)]


class SignupBody(BaseModel):
    """A "role" in the request is ignored, because there is no field for it."""

    email: Email
    password: Annotated[str, StringConstraints(min_length=6, max_length=1000)]
    name: Name


def user_part(user: User, claims: dict) -> dict:
    """The user, as the website gets it."""
    role = "admin" if claims.get("role") == "admin" else "fan"
    return {"id": user.id, "email": user.email, "name": user.name, "role": role}


@router.post("/auth/signup", status_code=201)
async def signup(body: SignupBody):
    # First the name. Once the account exists, a second try would say "email taken"
    verdict = await moderation.check(body.name)
    if not verdict.allowed:
        raise AppError(422, "ABUSIVE_CONTENT", "Please choose another name.")

    uid = await firebase.create_account(body.email, body.password, body.name)
    token = await firebase.sign_in(body.email, body.password)
    user = await User.create(id=uid, email=body.email, name=body.name)
    return {"token": token, "user": user_part(user, {})}  # {}: a new account is never an admin


@router.post("/auth/login")
async def login(body: LoginBody):
    token = await firebase.sign_in(body.email, body.password)
    claims = await firebase.read_token(token)  # the role is only in the token
    user = await find_user(claims)
    return {"token": token, "user": user_part(user, claims)}


@router.get("/auth/google")
async def google():
    return firebase.web_settings()


@router.get("/me")
async def me(user: CurrentUser, claims: Claims):
    return {"user": user_part(user, claims)}
