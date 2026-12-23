"""The guards: who is asking, and may they do this? PRD 14.3.

A route picks a guard by naming it as a parameter. The finished file is used like this:

    @router.post("/api/matches/demo/chat")
    async def send_message(user: CurrentUser, ...):      only logged-in fans get in here
        ...                                              user.name is "Rohan"

FastAPI runs the guard first. If the guard raises an AppError, send_message never starts.

What happens inside, when Rohan sends a chat message. The website adds a header with his token:

    Authorization: Bearer eyJhbGciOi...

    1. read_claims("Bearer eyJhbGciOi...")
         gives {"uid": "x7Kp", "email": "rohan@example.com", "name": "Rohan"}
    2. optional_user(claims)
         find_user(claims)   gives his row: User(id="x7Kp", name="Rohan", ...)
    3. current_user(user)
         there is a user, so he may in, and send_message gets his row

And who gets what:

                          OptionalUser     CurrentUser          AdminUser
    guest, no token       None             401 NOT_LOGGED_IN    401 NOT_LOGGED_IN
    fake or old token     401              401                  401
    fan                   his row          his row              403 ADMIN_ONLY
    admin                 their row        their row            their row

"Claims" are what the token says about its owner. Google signs the token, so nobody can change
what is in it or make one themselves.
"""

import random
from typing import Annotated

from fastapi import Depends, Header

from app.auth import firebase
from app.chat import moderation
from app.errors import AppError
from app.models import User


# READ: Header() tells FastAPI to put the request's "Authorization" header in this parameter.
# Without that header, it is None
async def read_claims(authorization: Annotated[str | None, Header()] = None) -> dict | None:
    """What the token says. None without a token: a guest."""
    if authorization is None:
        return None
    # Not None too: somebody with a broken login would silently become a guest
    if not authorization.startswith("Bearer "):
        raise AppError(401, "NOT_LOGGED_IN", "Please log in again.")
    token = authorization.removeprefix("Bearer ")
    return await firebase.read_token(token)


# READ: a short name for "run read_claims first, and give me its answer". A function below that
# has  claims: Claims  gets the dict, or None. FastAPI runs read_claims once per request, even
# if three functions ask for it
Claims = Annotated[dict | None, Depends(read_claims)]


async def find_user(claims: dict) -> User:
    """This person's row in our users table. Creates it if there is none."""
    user = await User.get_or_none(id=claims["uid"])
    if user is not None:
        return user

    # No row: this person clicked "Continue with Google" and never used our signup. So nobody
    # has checked the name yet, and we can't ask for another one in the middle of a request
    name = claims.get("name", "").strip()[:40]
    verdict = await moderation.check(name)
    if len(name) < 2 or not verdict.allowed:
        name = f"Fan{random.randint(1000, 9999)}"

    # Not create: right after a login the website sends several requests at once. The first one
    # makes the row, and get_or_create gives the others the same one
    user, _ = await User.get_or_create(
        id=claims["uid"], defaults={"email": claims["email"], "name": name}
    )
    return user


async def optional_user(claims: Claims) -> User | None:
    """Everyone may in. A guest is None."""
    if claims is None:
        return None
    return await find_user(claims)


OptionalUser = Annotated[User | None, Depends(optional_user)]


async def current_user(user: OptionalUser) -> User:
    """Only people who are logged in. A guest gets 401."""
    if user is None:
        raise AppError(401, "NOT_LOGGED_IN", "Please log in first.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


async def require_admin(user: CurrentUser, claims: Claims) -> User:
    """Only admins. A guest gets 401, a fan gets 403."""
    # Never compare the email: if the admin's account didn't exist yet, anybody could sign up
    # with that email. Only scripts/create_admin.py can set the role
    if claims.get("role") != "admin":
        raise AppError(403, "ADMIN_ONLY", "Only an admin can do this.")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
