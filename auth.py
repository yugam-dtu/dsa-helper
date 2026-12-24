import os
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from database import User, get_db

secret = os.environ["JWT_SECRET"]
if len(secret) < 32:
    raise RuntimeError("Set JWT_SECRET to at least 32 random characters")
hasher = PasswordHasher()
dummy_hash = hasher.hash(os.urandom(32))


def verify(user, password):
    try:
        hasher.verify(user.password_hash if user else dummy_hash, password)
    except VerifyMismatchError:
        return False
    return user is not None


def issue(user):
    claims = {"sub": str(user.id), "exp": datetime.now(UTC) + timedelta(hours=12)}
    return {
        "access_token": jwt.encode(claims, secret, algorithm="HS256"),
        "token_type": "bearer",
    }


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    try:
        claims = jwt.decode(
            credentials.credentials,
            secret,
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
        user = db.get(User, int(claims["sub"]))
    except (jwt.InvalidTokenError, ValueError):
        user = None
    if not user:
        raise HTTPException(401, "Please sign in again")
    return user
