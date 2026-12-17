from datetime import (
    datetime,
    timedelta,
    timezone,
)
from uuid import uuid4
from fastapi import HTTPException, status
from jose import jwt, JWTError
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from app.models.token_blacklist import TokenBlacklist
from app.models.user import User
from app.core.config import settings
from app.core.security import hash_token
from app.features.auth import repository as token_repo
from app.repositories import user as user_repo


def create_access_token(data: dict):
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    data.update({"exp": expire, "jti": uuid4().hex})
    return jwt.encode(data, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(data: dict):
    expire = datetime.now(timezone.utc) + timedelta(days=7)
    data.update({"exp": expire, "jti": uuid4().hex})
    return jwt.encode(data, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_session_tokens(user: User):
    claims = {"sub": user.email, "session_version": user.session_version}
    return {
        "access_token": create_access_token({**claims, "role": user.role, "type": "access"}),
        "refresh_token": create_refresh_token({**claims, "type": "refresh"}),
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
        },
    }


def refresh_access_token(db: Session, refresh_token: str):
    try:
        payload = jwt.decode(
            refresh_token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        email = payload.get("sub")
        if email is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token",
            )
        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type"
            )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    blacklisted = token_repo.get_blacklisted_token(db, hash_token(refresh_token))
    if blacklisted:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
        )
    user = user_repo.get_user_by_email(db, email)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="User inactive"
        )
    if payload.get("session_version", 0) != user.session_version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Session has expired"
        )

    # Capture the checked version before blacklisting commits and expires the ORM user.
    tokens = create_session_tokens(user)
    blacklist_token(db, refresh_token, "refresh")
    return tokens


def revoke_session(db: Session, access_token: str, refresh_token: str):
    entries = []
    subjects = []
    for token, token_type in ((access_token, "access"), (refresh_token, "refresh")):
        try:
            payload = jwt.decode(
                token,
                settings.SECRET_KEY,
                algorithms=[settings.ALGORITHM],
                options={"verify_exp": False},
            )
            if payload.get("type") != token_type or not payload.get("sub"):
                raise JWTError("Invalid token claims")
            expires_at = datetime.fromtimestamp(int(payload["exp"]), timezone.utc)
        except (JWTError, KeyError, ValueError, TypeError, OverflowError, OSError):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
            ) from None
        subjects.append(payload["sub"])
        if expires_at >= datetime.now(timezone.utc).replace(microsecond=0):
            entries.append({
                "token": hash_token(token),
                "token_type": token_type,
                "expired_at": expires_at.astimezone().replace(tzinfo=None),
            })

    if subjects[0] != subjects[1]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token pair"
        )
    if entries:
        db.execute(insert(TokenBlacklist).values(entries).on_conflict_do_nothing(
            index_elements=[TokenBlacklist.token]
        ))
        db.commit()
    return subjects[0]


def blacklist_token(db, token: str, token_type: str):
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        exp = payload.get("exp")
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )
    entry = TokenBlacklist(
        token=hash_token(token),
        token_type=token_type,
        expired_at=datetime.fromtimestamp(exp),
    )
    token_repo.create_token(db, entry)
