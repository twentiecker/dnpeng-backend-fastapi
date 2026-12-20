import argparse
import sys

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import update

from app.models.user import User


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Ubah nama tampilan akun admin berdasarkan alamat email."
    )
    parser.add_argument("--email", required=True, help="Alamat email akun admin.")
    parser.add_argument("--name", required=True, help="Nama tampilan baru.")
    args = parser.parse_args(argv)

    try:
        email = TypeAdapter(EmailStr).validate_python(args.email)
    except ValidationError:
        parser.error("Alamat email admin tidak valid.")

    name = args.name.strip()
    if not name:
        parser.error("Nama tampilan tidak boleh kosong.")

    from app.db.session import SessionLocal

    with SessionLocal.begin() as db:
        result = db.execute(
            update(User)
            .where(User.email == email, User.role == "admin")
            .values(name=name)
        )
        if result.rowcount == 0:
            print("Akun admin dengan email tersebut tidak ditemukan.", file=sys.stderr)
            return 1

    print("Nama tampilan admin berhasil diperbarui.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
