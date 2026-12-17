from fastapi import (
    HTTPException,
    UploadFile,
    status,
)
from contextlib import contextmanager
from datetime import datetime
from itertools import zip_longest
import logging
from pathlib import Path
from shutil import copyfileobj
from uuid import uuid4

from pypdf import PdfReader
from pypdf.errors import PyPdfError
from pypdf.generic import ArrayObject, NullObject, StreamObject

from app.core.config import settings
from app.features.projects.schema import ProjectDocumentCreate


MAX_PROJECT_DOCUMENTS = 10
logger = logging.getLogger(__name__)


def generate_document_id(category: str) -> str:
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
    suffix = uuid4().hex[:4]

    return f"{category}_{timestamp}_{suffix}"


def project_file_root() -> Path:
    base = settings.BASE_PATH_CPANEL if settings.ENV == "cpanel" else settings.BASE_PATH
    return (Path(base) / "projects").resolve()


def resolve_project_file(file_path: str) -> Path:
    root = project_file_root()
    path = Path(file_path.replace("\\", "/"))
    if not path.is_absolute():
        # Existing records were stored relative to the repository.
        prefix = Path("public/files/projects")
        path = root / path.relative_to(prefix) if path.is_relative_to(prefix) else path
    path = path.resolve()
    if path == root or not path.is_relative_to(root):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid path"
        )
    return path


def project_upload_error(errors):
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail={"message": "Periksa kembali data unggahan proyek.", "errors": errors},
    )


def _validate_page_contents(page):
    if "/Contents" not in page:
        return

    contents = page["/Contents"].get_object()
    if isinstance(contents, NullObject):
        return
    streams = contents if isinstance(contents, ArrayObject) else (contents,)
    if any(not isinstance(stream.get_object(), StreamObject) for stream in streams):
        raise ValueError("Invalid PDF page content stream")

    # Accessing operations forces pypdf to decode the stream and parse the instructions.
    _ = page.get_contents().operations


def validate_project_pdf(file: UploadFile):
    if Path(file.filename or "").suffix.lower() != ".pdf":
        raise ValueError("Nama file harus berakhiran .pdf.")

    signature = file.file.read(5)
    file.file.seek(0)
    if not signature:
        raise ValueError("File PDF kosong.")
    if signature != b"%PDF-":
        raise ValueError("Isi file tidak berformat PDF.")

    page_number = None
    try:
        with PdfReader(file.file) as reader:
            needs_password = reader.is_encrypted and not reader.decrypt("")
            has_pages = not needs_password and bool(reader.pages)
            if has_pages:
                for page_number, page in enumerate(reader.pages, start=1):
                    _validate_page_contents(page)
    except (PyPdfError, IndexError, KeyError, TypeError, ValueError, OverflowError,
            RecursionError, NotImplementedError) as exc:
        if page_number is not None:
            raise ValueError(f"Isi halaman {page_number} PDF tidak dapat dibaca.") from exc
        raise ValueError("Struktur PDF tidak dapat dibaca. Periksa file lalu coba lagi.") from exc
    finally:
        file.file.seek(0)

    if needs_password:
        raise ValueError("PDF memerlukan kata sandi untuk dibuka.")
    if not has_pages:
        raise ValueError("PDF tidak memiliki halaman.")


@contextmanager
def save_project_uploads(category: str, titles: list[str], files: list[UploadFile]):
    count = max(len(titles), len(files))
    if not 1 <= count <= MAX_PROJECT_DOCUMENTS:
        raise project_upload_error([{
            "message": f"Unggah 1 sampai {MAX_PROJECT_DOCUMENTS} dokumen PDF.",
        }])

    errors = []
    for number, (title, file) in enumerate(zip_longest(titles, files), start=1):
        location = {"document": number, "filename": file.filename if file else None}
        if not title or not title.strip():
            errors.append({**location, "message": "Judul dokumen wajib diisi."})
        if file is None:
            errors.append({**location, "message": "Pilih file PDF untuk dokumen ini."})
            continue
        try:
            validate_project_pdf(file)
        except ValueError as exc:
            errors.append({**location, "message": str(exc)})
    if errors:
        raise project_upload_error(errors)

    root = project_file_root()
    root.mkdir(parents=True, exist_ok=True)
    created = []
    documents = []
    try:
        for title, file in zip(titles, files):
            filename = f"{uuid4().hex}.pdf"
            path = root / filename
            with path.open("xb") as output:
                created.append(path)
                copyfileobj(file.file, output)
            documents.append(ProjectDocumentCreate(
                document_id=category,
                document=title.strip(),
                file_path=f"public/files/projects/{filename}",
            ))
        yield documents
    except Exception:
        for path in created:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                logger.exception("Failed to clean up project upload %s", path.name)
        raise
