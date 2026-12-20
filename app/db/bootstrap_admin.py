import argparse
import getpass
import os
import sys

from pydantic import EmailStr, TypeAdapter, ValidationError
from pydantic_core import PydanticCustomError
from sqlalchemy.exc import IntegrityError

from app.core.security import hash_password
from app.models.user import User
from app.repositories.user import get_user_by_email
from app.schemas.password import validate_new_password


def _existing_user_result(user: User) -> int:
    if user.role == "admin" and user.is_active:
        print("Admin aktif sudah ada. Akun tidak diubah.")
        return 0
    print(
        "Email sudah terdaftar dan bukan admin aktif. Akun tidak diubah.",
        file=sys.stderr,
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Buat admin awal secara eksplisit tanpa mengubah akun yang sudah ada.",
        epilog=(
            "Gunakan BOOTSTRAP_ADMIN_PASSWORD di environment proses untuk mode noninteraktif. "
            "Jika variabel itu tidak disetel, password diminta tanpa ditampilkan."
        ),
    )
    parser.add_argument(
        "--email", default=os.getenv("BOOTSTRAP_ADMIN_EMAIL"), help="Email admin, atau isi BOOTSTRAP_ADMIN_EMAIL."
    )
    parser.add_argument(
        "--name", default=os.getenv("BOOTSTRAP_ADMIN_NAME"), help="Nama admin, atau isi BOOTSTRAP_ADMIN_NAME."
    )
    args = parser.parse_args(argv)

    if not args.email:
        parser.error("Email admin wajib diisi.")
    try:
        email = TypeAdapter(EmailStr).validate_python(args.email)
    except ValidationError:
        parser.error("Alamat email admin tidak valid.")

    from app.db.session import SessionLocal

    with SessionLocal() as db:
        existing = get_user_by_email(db, email)
        if existing is not None:
            return _existing_user_result(existing)

        name = (args.name or "").strip()
        if not name:
            parser.error("Nama admin wajib diisi.")

        password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD")
        if password is None:
            if not sys.stdin.isatty():
                parser.error("Setel BOOTSTRAP_ADMIN_PASSWORD untuk mode noninteraktif.")
            password = getpass.getpass("Password admin baru: ")
            if password != getpass.getpass("Konfirmasi password: "):
                parser.error("Konfirmasi password tidak cocok.")
        try:
            validate_new_password(password)
        except PydanticCustomError as error:
            parser.error(str(error))

        db.add(
            User(
                name=name,
                email=email,
                role="admin",
                hashed_password=hash_password(password),
                is_active=True,
            )
        )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            existing = get_user_by_email(db, email)
            if existing is not None:
                return _existing_user_result(existing)
            print("Admin gagal dibuat karena kendala integritas database.", file=sys.stderr)
            return 1

    print("Admin berhasil dibuat.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
