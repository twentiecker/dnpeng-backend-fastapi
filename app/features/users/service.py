from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy.orm import Session
from app.core.security import verify_password, hash_password
from app.models.user import User
from app.features.users.repository import (
    get_users_role,
    update_password,
    search_users,
)
from app.features.users.schema import ChangePasswordRequest


def get_users_by_role(role: str, db: Session):
    users = get_users_role(role, db)

    enriched_users = []

    for user in users:
        enriched_users.append(
            {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "role": user.role,
                "created_at": user.created_at,
            }
        )

    # sort descending (terbaru dulu)
    sorted_users = sorted(enriched_users, key=lambda x: x["created_at"], reverse=True)

    # ✅ baru format setelah sorting
    result = []
    for user in sorted_users:
        result.append(
            {
                "id": user["id"],
                "name": user["name"],
                "email": user["email"],
                "role": user["role"],
                "date": user["created_at"].strftime("%d %b %Y"),
            }
        )

    return result


def _password_field_error(field: str, message: str):
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={"errors": [{"field": field, "message": message}]},
    )


def change_password(
    payload: ChangePasswordRequest,
    current_user: User,
    db: Session,
):
    if not verify_password(payload.old_password, current_user.hashed_password):
        raise _password_field_error("old_password", "Password lama salah.")

    if payload.new_password != payload.confirm_password:
        raise _password_field_error("confirm_password", "Konfirmasi password tidak cocok.")

    if payload.new_password == payload.old_password:
        raise _password_field_error(
            "new_password", "Password baru tidak boleh sama dengan password lama."
        )

    hashed_password = hash_password(payload.new_password)
    if not update_password(current_user, hashed_password, db):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Password sudah berubah. Silakan masuk kembali.",
        )

    return {"message": "Password berhasil diperbarui."}


def search_users_service(
    db: Session,
    keyword: str,
):
    keyword = keyword.strip()

    if not keyword:
        return []

    return search_users(
        db=db,
        keyword=keyword,
    )
