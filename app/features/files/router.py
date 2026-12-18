from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Form,
    Depends,
    HTTPException,
    status,
    # Response,
)
from sqlalchemy.orm import Session
from fastapi.responses import FileResponse
from app.models.files import Files
from app.models.user import User
from app.features.files.schema import FileUploadResponse
from app.features.files.service import (
    upload_document,
    get_files_by_category,
    get_recent_files,
)
from app.api.deps import get_db, get_current_user, require_role
from app.core.config import settings
import os

router = APIRouter(dependencies=[Depends(get_current_user)])
require_files_admin = require_role("admin")
FILE_TRANSFER_HEADERS = {"Cache-Control": "private, no-store", "Vary": "Origin"}
LAPRES_FILE_CATEGORIES = frozenset({
    "lapres",
    "intl", "bca", "bri", "mandiri", "danamon", "bi",
    "lps", "core", "indef", "pefindo", "samuel",
    "bkpm", "djsef", "kemenko", "kemenkeu",
    "pengeluaran", "produksi", "suplemen",
})


def readable_categories(user: User) -> frozenset[str] | None:
    if user.role == "lapres":
        return LAPRES_FILE_CATEGORIES
    if user.role == "dnp":
        return frozenset({"lapres"})
    return None


def check_category_access(user: User, category: str):
    allowed = readable_categories(user)
    if allowed is not None and category not in allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")


@router.post(
    "/upload",
    response_model=FileUploadResponse,
    dependencies=[Depends(require_files_admin)],
)
def upload_file(
    file: UploadFile = File(...),
    jenis_file: str = Form(...),
    tanggal_rilis: str = Form(...),
    register_file: bool = Form(True),
    db: Session = Depends(get_db),
):
    try:
        result = upload_document(file, jenis_file, tanggal_rilis, db, register_file)
        return result
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )


# @router.get("/{category}")
# def get_files(category: str):
#     return get_files_by_category(category)


@router.get("/{category}")
def get_files(
    category: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    check_category_access(current_user, category)
    return get_files_by_category(category, db)


@router.get("/data/recent")
def get_recent(
    limit: int = 6,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_recent_files(limit, db, categories=readable_categories(current_user))


@router.get("/download/{id}")
def download_file(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    file = db.query(Files).filter(Files.id == id).first()
    if not file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="File not found"
        )

    check_category_access(current_user, file.jenis_file)

    if settings.ENV == "cpanel":
        base_path = settings.BASE_PATH_CPANEL
        relative_path = file.file_path.replace("public/files/", "")
    else:
        base_path = os.getcwd()
        relative_path = file.file_path

    file_path = os.path.join(base_path, relative_path)
    # 🔒 validasi file ada
    if not os.path.exists(file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"File not found: {file_path}"
        )

    return FileResponse(
        path=file_path,
        filename=file.filename,
        media_type="application/octet-stream",
        headers=FILE_TRANSFER_HEADERS,
    )


# @router.get("/view/{id}")
# def view_file(id: int, db: Session = Depends(get_db)):
#     file = db.query(Files).filter(Files.id == id).first()
#     if not file:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail="File not found"
#         )

#     if settings.ENV == "cpanel":
#         base_path = settings.BASE_PATH_CPANEL
#         relative_path = file.file_path.replace("public/files/", "")
#     else:
#         base_path = os.getcwd()
#         relative_path = file.file_path

#     file_path = os.path.join(base_path, relative_path)
#     # 🔒 validasi file ada
#     if not os.path.exists(file_path):
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail=f"File not found: {file_path}"
#         )

#     # # Baca file content
#     # with open(file_path, "rb") as f:
#     #     file_content = f.read()

#     # # Set header Content-Disposition secara MANUAL
#     # headers = {"Content-Disposition": f'inline; filename="{file.filename}"'}

#     # return Response(content=file_content, media_type="application/pdf", headers=headers)

#     return FileResponse(
#         path=file_path,
#         media_type="application/pdf",  # ganti sesuai tipe dokumen, misal 'application/msword' untuk .doc
#         headers={"Content-Disposition": f'inline; filename="{file.filename}"'},
#     )


@router.get("/view/{filename}")
def view_file(
    filename: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    file_id: int | None = None,
):
    query = db.query(Files).filter(Files.filename == filename)
    if file_id is not None:
        query = query.filter(Files.id == file_id)
    elif (allowed := readable_categories(current_user)) is not None:
        # Keep filename-only previews compatible when a name appears in several categories.
        query = query.order_by(
            Files.jenis_file.in_(allowed).desc(),
            (Files.jenis_file == "lapres").desc(),
            Files.id,
        )
    file = query.first()
    if not file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="File not found"
        )

    check_category_access(current_user, file.jenis_file)

    if settings.ENV == "cpanel":
        base_path = settings.BASE_PATH_CPANEL
        relative_path = file.file_path.replace("public/files/", "")
    else:
        base_path = os.getcwd()
        relative_path = file.file_path

    file_path = os.path.join(base_path, relative_path)
    # 🔒 validasi file ada
    if not os.path.exists(file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"File not found: {file_path}"
        )

    # # Baca file content
    # with open(file_path, "rb") as f:
    #     file_content = f.read()

    # # Set header Content-Disposition secara MANUAL
    # headers = {"Content-Disposition": f'inline; filename="{file.filename}"'}

    # return Response(content=file_content, media_type="application/pdf", headers=headers)

    return FileResponse(
        path=file_path,
        media_type="application/pdf",  # ganti sesuai tipe dokumen, misal 'application/msword' untuk .doc
        headers=FILE_TRANSFER_HEADERS,
    )


@router.delete("", dependencies=[Depends(require_files_admin)])
def delete_file_by_path(id: int, db: Session = Depends(get_db)):
    file = db.query(Files).filter(Files.id == id).first()
    if not file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="File not found"
        )

    if settings.ENV == "cpanel":
        base_path = settings.BASE_PATH_CPANEL
        relative_path = file.file_path.replace("public/files/", "")
    else:
        base_path = os.getcwd()
        relative_path = file.file_path

    file_path = os.path.join(base_path, relative_path)
    if not file_path.startswith(os.path.abspath(base_path)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid path"
        )

    if os.path.exists(file_path):
        os.remove(file_path)

    db.delete(file)
    db.commit()

    return {"message": "Deleted successfully"}


# -----------------------------
# Router untuk Development
# -----------------------------
# @router.get("/download/{category}/{filename}")
# def download_file(category: str, filename: str):
#     # 🔒 validasi category
#     if category not in settings.ALLOWED_CATEGORIES:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail="Category not found"
#         )
#     # __file__ ada di app/features/ → naik dua level ke project root
#     project_root = os.path.dirname(
#         os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
#     )
#     file_path = os.path.join(project_root, "public", "files", category, filename)
#     # 🔒 validasi file ada
#     if not os.path.exists(file_path):
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail=f"File not found: {file_path}"
#         )
#     return FileResponse(
#         path=file_path, filename=filename, media_type="application/octet-stream"
#     )


# # yang dipake ini sebelumnya
# @router.get("/download/{id}")
# def download_file(id: int, db: Session = Depends(get_db)):
#     # 🔒 validasi category
#     # if category not in settings.ALLOWED_CATEGORIES:
#     #     raise HTTPException(
#     #         status_code=status.HTTP_404_NOT_FOUND, detail="Category not found"
#     #     )
#     file = db.query(Files).filter(Files.id == id).first()
#     if not file:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail="File not found"
#         )

#     # __file__ ada di app/features/ → naik dua level ke project root
#     project_root = os.path.dirname(
#         os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
#     )

#     file_path = os.path.join(project_root, file.file_path)
#     # 🔒 validasi file ada
#     if not os.path.exists(file_path):
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail=f"File not found: {file_path}"
#         )

#     return FileResponse(
#         path=file_path, filename=file.filename, media_type="application/octet-stream"
#     )


# -----------------------------
# Router untuk CPanel
# -----------------------------
# @router.get("/download/{category}/{filename}")
# def download_file(category: str, filename: str):
#     filename = unquote(filename)
#     if category not in settings.ALLOWED_CATEGORIES:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail="Category not found"
#         )
#     file_path = os.path.join(settings.BASE_PATH_CPANEL, category, filename)
#     try:
#         return FileResponse(
#             path=file_path,
#             filename=filename,
#             media_type="application/octet-stream",
#         )
#     except Exception as e:
#         # ini untuk debug sementara
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail=f"Internal error: {e}",
#         )


# # yang dipake ini sebelumnya
# @router.get("/download/{id}")
# def download_file(id: int, db: Session = Depends(get_db)):
#     # filename = unquote(filename)
#     # if category not in settings.ALLOWED_CATEGORIES:
#     #     raise HTTPException(
#     #         status_code=status.HTTP_404_NOT_FOUND, detail="Category not found"
#     #     )

#     file = db.query(Files).filter(Files.id == id).first()
#     if not file:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail="File not found"
#         )

#     file_path = os.path.join(
#         settings.BASE_PATH_CPANEL, file.file_path.replace("public/files/", "")
#     )
#     print(file_path)
#     try:
#         return FileResponse(
#             path=file_path,
#             filename=file.filename,
#             media_type="application/octet-stream",
#         )
#     except Exception as e:
#         # ini untuk debug sementara
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail=f"Internal error: {e}",
#         )


# -----------------------------
# Router untuk Development
# -----------------------------
# @router.get("/view/{category}/{filename}")
# def view_file(category: str, filename: str):
#     # 🔒 validasi category
#     if category not in settings.ALLOWED_CATEGORIES:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail="Category not found"
#         )
#     project_root = os.path.dirname(
#         os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
#     )
#     file_path = os.path.join(project_root, "public", "files", category, filename)
#     # 🔒 validasi file ada
#     if not os.path.exists(file_path):
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail=f"File not found: {file_path}"
#         )
#     # FileResponse tanpa 'attachment' → browser akan coba buka langsung
#     return FileResponse(
#         path=file_path,
#         media_type="application/pdf",  # ganti sesuai tipe dokumen, misal 'application/msword' untuk .doc
#     )


# # # yang dipake ini sebelumnya
# @router.get("/view/{id}")
# def view_file(id: int, db: Session = Depends(get_db)):
#     # 🔒 validasi category
#     # if category not in settings.ALLOWED_CATEGORIES:
#     #     raise HTTPException(
#     #         status_code=status.HTTP_404_NOT_FOUND, detail="Category not found"
#     #     )

#     file = db.query(Files).filter(Files.id == id).first()
#     if not file:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail="File not found"
#         )

#     project_root = os.path.dirname(
#         os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
#     )

#     file_path = os.path.join(project_root, file.file_path)
#     # 🔒 validasi file ada
#     if not os.path.exists(file_path):
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail=f"File not found: {file_path}"
#         )

#     # FileResponse tanpa 'attachment' → browser akan coba buka langsung
#     return FileResponse(
#         path=file_path,
#         media_type="application/pdf",  # ganti sesuai tipe dokumen, misal 'application/msword' untuk .doc
#     )


# -----------------------------
# Router untuk CPanel
# -----------------------------
# @router.get("/view/{category}/{filename}")
# def download_file(category: str, filename: str):
#     filename = unquote(filename)
#     if category not in settings.ALLOWED_CATEGORIES:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail="Category not found"
#         )
#     file_path = os.path.join(settings.BASE_PATH_CPANEL, category, filename)
#     try:
#         return FileResponse(
#             path=file_path,
#             media_type="application/pdf",
#         )
#     except Exception as e:
#         # ini untuk debug sementara
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail=f"Internal error: {e}",
#         )


# -----------------------------
# Router untuk Development
# -----------------------------
# @router.delete("")
# def delete_file_by_path(id: int, db: Session = Depends(get_db)):
#     file = db.query(Files).filter(Files.id == id).first()
#     if not file:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail="File not found"
#         )

#     project_root = os.path.dirname(
#         os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
#     )

#     file_path = os.path.join(project_root, file.file_path)
#     if not file_path.startswith(os.path.abspath(project_root)):
#         raise HTTPException(
#             status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid path"
#         )

#     if os.path.exists(file_path):
#         os.remove(file_path)

#     db.delete(file)
#     db.commit()

#     return {"message": "Deleted successfully"}


# -----------------------------
# Router untuk CPanel
# -----------------------------
# @router.delete("")
# def delete_file_by_path(id: int, db: Session = Depends(get_db)):
#     file = db.query(Files).filter(Files.id == id).first()
#     if not file:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND, detail="File not found"
#         )

#     file_path = os.path.join(settings.BASE_PATH_CPANEL, file.file_path)

#     if not file_path.startswith(os.path.abspath(settings.BASE_PATH_CPANEL)):
#         raise HTTPException(
#             status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid path"
#         )

#     if os.path.exists(file_path):
#         os.remove(file_path)

#     db.delete(file)
#     db.commit()

#     return {"message": "Deleted successfully"}
