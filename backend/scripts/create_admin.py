"""Makes the admin account. Run it once per environment, safe to run twice. PRD 14.5.

From backend/, with ADMIN_EMAIL and ADMIN_PASSWORD in .env:
    uv run python -m scripts.create_admin

It puts {"role": "admin"} on the account in Firebase. From the next login on, Firebase writes it
into the token, and require_admin in auth/deps.py looks for it. No address of our API can do
this, so a fan can never become an admin.

This login is public, in the README. Whoever has it can also change its password or delete the
account, through Google directly. Then run this again: it puts everything back.

Don't use an email you sign in to Google with: Google sign-in would remove the password.
"""

from firebase_admin import auth

from app.auth import firebase
from app.config import settings


def main() -> None:
    email, password = settings.admin_email, settings.admin_password
    if not email or len(password) < 6:
        raise SystemExit("Fill in ADMIN_EMAIL and ADMIN_PASSWORD (6 or more characters) in .env")

    app = firebase.get_app()
    try:
        account = auth.get_user_by_email(email, app=app)
    except auth.UserNotFoundError:
        # The same id every time. If the account is ever deleted and made again, it still belongs
        # to its old row in our users table. With a new id, that email would be there twice
        account = auth.create_user(
            uid="admin", email=email, password=password, display_name="Admin", app=app
        )
    else:
        # Somebody else may have signed up with this email first, with a password they know.
        # Set ours before the account becomes an admin. This also ends their login
        auth.update_user(account.uid, password=password, app=app)

    auth.set_custom_user_claims(account.uid, {"role": "admin"}, app=app)
    print("The admin is ready. Log in again to get a token with the role in it.")


if __name__ == "__main__":
    main()
