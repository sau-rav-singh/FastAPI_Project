import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated

import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

PROJECT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_DIR / ".env")

JWT_SECRET = os.getenv("TASK_CRUD_JWT_SECRET", "")
REGISTRATION_ENABLED = os.getenv("TASK_CRUD_REGISTRATION_ENABLED", "").lower() in {
    "1",
    "true",
    "yes",
    "on",
}
JWT_ALGORITHM = "HS256"
TOKEN_LIFETIME = timedelta(minutes=30)
bearer_scheme = HTTPBearer()


class UserContext(BaseModel):
    username: str
    role: str


def validate_auth_configuration() -> None:
    if len(JWT_SECRET) < 32 or JWT_SECRET.startswith("replace-with-"):
        raise RuntimeError(
            "Set TASK_CRUD_JWT_SECRET to a random value of at least 32 characters."
        )


def issue_token(username: str, role: str) -> tuple[str, int]:
    validate_auth_configuration()
    expires_at = datetime.now(UTC) + TOKEN_LIFETIME
    token = jwt.encode(
        {"sub": username, "role": role, "exp": expires_at},
        JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )
    return token, int(TOKEN_LIFETIME.total_seconds())


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
) -> UserContext:
    validate_auth_configuration()
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        username = payload.get("sub")
        role = payload.get("role")
        if not isinstance(username, str) or not isinstance(role, str) or role not in {"admin", "user"}:
            raise unauthorized
    except jwt.InvalidTokenError as error:
        raise unauthorized from error
    return UserContext(username=username, role=role)


async def require_admin(
    user: Annotated[UserContext, Depends(get_current_user)],
) -> UserContext:
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required",
        )
    return user
