from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)

from sqlalchemy.orm import Session
from typing import Literal

from app.models.user import User
from app.models.project import Project
from app.features.users.schema import UserMiniResponse
from app.api.deps import get_db, get_current_user

from app.features.projects.schema import (
    ProjectCreate,
    ProjectResponse,
    ProjectDocumentResponse,
    ProjectDocumentDetailResponse,
    ProjectDocumentStatusUpdate,
    MessageResponse,
    ProjectUpdate,
    ProjectSummaryResponse,
    ProjectMemberResponse,
    ProjectMemberCreate,
)

from app.features.projects.service import (
    create_project_service,
    get_projects_service,
    get_project_detail_service,
    add_document_to_project_service,
    update_project_document_status_service,
    delete_project_document_service,
    update_project_service,
    delete_project_service,
    get_project_summary_service,
    get_project_document_by_id_service,
    finish_project_document_service,
    get_project_members_service,
    add_project_member_service,
    remove_project_member_service,
    search_project_member_candidates,
    get_project_or_404,
)

from app.features.projects.access import is_project_member, require_project_access, require_project_category, visible_project_query
from app.features.projects.file_cleanup import run_project_file_cleanup
from app.features.projects.utils import (
    project_upload_error,
    resolve_project_file,
    save_project_uploads,
)
from app.models.project_document import ProjectDocument
from fastapi.responses import FileResponse

router = APIRouter(dependencies=[Depends(get_current_user)])


@router.post(
    "",
    response_model=ProjectResponse,
)
def create_project(
    category: str = Form(...),
    project: str = Form(...),
    titles: list[str] = Form(...),
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    category = category.strip().lower()
    project = project.strip()
    errors = []
    if category not in {"brs", "lapres"}:
        errors.append({"field": "Kategori", "message": "Pilih kategori BRS atau Lapres."})
    if not project:
        errors.append({"field": "Nama proyek", "message": "Nama proyek wajib diisi."})
    if errors:
        raise project_upload_error(errors)

    require_project_category(current_user, category)
    with save_project_uploads(category, titles, files) as documents:
        created = create_project_service(
            db=db,
            payload=ProjectCreate(category=category, project=project, documents=documents),
            current_user=current_user,
        )
        response = ProjectResponse.model_validate(created)
        db.commit()
    return response


@router.get(
    "",
    response_model=list[ProjectResponse],
)
def get_projects(
    category: str,
    scope: Literal["browse", "manage"] = "browse",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_projects_service(db, category, current_user, manage=scope == "manage")


@router.get(
    "/data/summary",
    response_model=ProjectSummaryResponse,
)
def get_project_summary_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_project_summary_service(
        db=db,
        current_user=current_user,
    )


@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
)
def get_project_detail(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_project_detail_service(
        db=db,
        project_id=project_id,
        current_user=current_user,
    )


@router.post(
    "/{project_id}/documents",
    response_model=list[ProjectDocumentResponse],
)
def add_document_to_project(
    project_id: str,
    titles: list[str] = Form(...),
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_or_404(db, project_id)
    require_project_access(project, current_user)
    with save_project_uploads(project.category, titles, files) as documents:
        created = add_document_to_project_service(
            db=db,
            project_id=project_id,
            payload=documents,
            current_user=current_user,
        )
        response = [ProjectDocumentResponse.model_validate(doc) for doc in created]
        db.commit()
    return response


@router.patch(
    "/{project_id}/documents/{document_id}/status",
    response_model=ProjectDocumentResponse,
)
def update_project_document_status(
    project_id: str,
    document_id: str,
    payload: ProjectDocumentStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return update_project_document_status_service(
        db=db,
        project_id=project_id,
        document_id=document_id,
        payload=payload,
        current_user=current_user,
    )


@router.delete(
    "/{project_id}/documents/{document_id}",
    response_model=MessageResponse,
)
def delete_project_document(
    project_id: str,
    document_id: str,
    background_tasks: BackgroundTasks,
    force: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    response = delete_project_document_service(
        db=db,
        project_id=project_id,
        document_id=document_id,
        force=force,
        current_user=current_user,
    )
    background_tasks.add_task(run_project_file_cleanup)
    return response


@router.patch(
    "/{project_id}",
    response_model=ProjectResponse,
)
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_project_service(
        db=db, project_id=project_id, payload=payload, current_user=current_user
    )


@router.delete("/{project_id}")
def delete_project(
    project_id: str,
    background_tasks: BackgroundTasks,
    force: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    response = delete_project_service(
        db=db,
        project_id=project_id,
        force=force,
        current_user=current_user,
    )
    background_tasks.add_task(run_project_file_cleanup)
    return response


@router.get(
    "/document/{document_id}",
    response_model=ProjectDocumentDetailResponse,
)
def get_project_document_by_id_endpoint(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    document = get_project_document_by_id_service(
        db=db,
        document_id=document_id,
        current_user=current_user,
    )
    return {
        **ProjectDocumentResponse.model_validate(document).model_dump(),
        "can_review": is_project_member(document.project, current_user),
    }


@router.get("/view/{reference}")
def view_file(
    reference: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    file = db.get(ProjectDocument, reference)
    if file is not None:
        require_project_access(file.project, current_user)
    else:
        # Legacy clients used a display title instead of the document ID.
        visible_ids = visible_project_query(db, current_user).with_entities(Project.id)
        file = db.query(ProjectDocument).filter(
            ProjectDocument.document == reference,
            ProjectDocument.project_id.in_(visible_ids),
        ).order_by(ProjectDocument.id).first()
    if not file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="File not found"
        )

    file_path = resolve_project_file(file.file_path)
    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="File not found"
        )

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        headers={"Cache-Control": "private, no-store", "Vary": "Origin"},
    )


@router.patch(
    "/document/{document_id}/finish",
    response_model=ProjectDocumentResponse,
)
def finish_project_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return finish_project_document_service(
        db=db,
        document_id=document_id,
        current_user=current_user,
    )


@router.get(
    "/{project_id}/members",
    response_model=list[ProjectMemberResponse],
)
def get_project_members(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_project_members_service(
        db=db,
        project_id=project_id,
        current_user=current_user,
    )


@router.get(
    "/{project_id}/members/search",
    response_model=list[UserMiniResponse],
)
def search_project_members(
    project_id: str,
    q: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return search_project_member_candidates(db, project_id, q, current_user)


@router.post(
    "/{project_id}/members",
    response_model=ProjectMemberResponse,
)
def add_project_member(
    project_id: str,
    payload: ProjectMemberCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return add_project_member_service(
        db=db,
        project_id=project_id,
        user_id=payload.user_id,
        current_user=current_user,
    )


@router.delete(
    "/{project_id}/members/{user_id}",
    response_model=MessageResponse,
)
def remove_project_member(
    project_id: str,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return remove_project_member_service(
        db=db,
        project_id=project_id,
        user_id=user_id,
        current_user=current_user,
    )
