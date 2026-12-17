from sqlalchemy.orm import Session
from app.models.user import User
from sqlalchemy import or_


def get_users_role(role: str, db: Session):
    return db.query(User).filter(User.role == role).all()


def update_password(
    user: User,
    hashed_password: str,
    db: Session,
) -> bool:
    # A concurrent change must verify the most recent password before writing.
    updated = (
        db.query(User)
        .filter(User.id == user.id, User.session_version == user.session_version)
        .update(
            {User.hashed_password: hashed_password, User.session_version: User.session_version + 1},
            synchronize_session=False,
        )
    )
    db.commit()
    return updated == 1


def search_users(
    db: Session,
    keyword: str,
    limit: int = 20,
    *,
    filters=(),
):
    return (
        db.query(User)
        .filter(
            User.is_active.is_(True),
            *filters,
            or_(
                User.name.ilike(f"%{keyword}%"),
                User.email.ilike(f"%{keyword}%"),
            ),
        )
        .order_by(User.name.asc())
        .limit(limit)
        .all()
    )
