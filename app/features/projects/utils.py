from fastapi import (
    HTTPException,
    UploadFile,
    status,
)
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from shutil import copyfileobj
from uuid import uuid4
from app.core.config import settings
from app.features.projects.schema import ProjectDocumentCreate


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


def delete_file(file_path: str):
    resolve_project_file(file_path).unlink(missing_ok=True)


@contextmanager
def save_project_uploads(category: str, titles: list[str], files: list[UploadFile]):
    if not files or len(titles) != len(files) or any(not title.strip() for title in titles):
        raise HTTPException(status_code=422, detail="Lengkapi judul dan file setiap dokumen")

    root = project_file_root()
    root.mkdir(parents=True, exist_ok=True)
    created = []
    documents = []
    try:
        for title, file in zip(titles, files):
            if Path(file.filename or "").suffix.lower() != ".pdf" or file.file.read(5) != b"%PDF-":
                raise HTTPException(status_code=422, detail="Dokumen harus berupa PDF")
            file.file.seek(0)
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
            path.unlink(missing_ok=True)
        raise
