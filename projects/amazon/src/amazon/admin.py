import argparse
import asyncio
import hmac
from getpass import getpass

from fastapi_service_core.passwords import hash_password
from pydantic import ValidationError
from pymongo.errors import DuplicateKeyError

from amazon import auth, store
from amazon.database import initialize_database
from amazon.models import RegisterRequest


async def _create_admin(email: str, password: str) -> None:
    await initialize_database()
    password_salt, password_digest = await asyncio.to_thread(hash_password, password)
    await store.create_user(email, password_salt, password_digest, "admin")


async def _reset_admin_password(email: str, password: str) -> bool:
    password_salt, password_digest = await asyncio.to_thread(hash_password, password)
    return await store.reset_admin_password(email, password_salt, password_digest)


def _prompt_credentials(action: str) -> RegisterRequest:
    try:
        credentials = RegisterRequest(
            email=input("Admin email: "),
            password=getpass("New admin password (12+ characters): "),
        )
    except ValidationError as error:
        raise SystemExit(str(error)) from error
    confirmation = getpass("Confirm new admin password: ")
    if not hmac.compare_digest(credentials.password, confirmation):
        raise SystemExit("Passwords do not match.")
    return credentials


def main() -> None:
    auth.validate_auth_configuration()
    parser = argparse.ArgumentParser(description="Manage Amazon administrator accounts.")
    parser.add_argument(
        "action",
        nargs="?",
        choices=("create", "reset-password"),
        default="create",
        help="Create an admin (default) or reset an existing admin password.",
    )
    action = parser.parse_args().action
    credentials = _prompt_credentials(action)

    try:
        if action == "reset-password":
            updated = asyncio.run(
                _reset_admin_password(credentials.email, credentials.password)
            )
            if not updated:
                raise SystemExit("No admin account exists for that email.")
            print(f"Admin password updated for {credentials.email}.")
        else:
            asyncio.run(_create_admin(credentials.email, credentials.password))
    except DuplicateKeyError as error:
        raise SystemExit("An account with that email already exists.") from error
    if action == "create":
        print(f"Admin account created for {credentials.email}.")


if __name__ == "__main__":
    main()
