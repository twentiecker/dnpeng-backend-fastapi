from uuid import uuid4
from datetime import datetime, timezone
from sqlalchemy import exists

from fastapi import (
    HTTPException,
    status,
)

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.comment import Comment
from app.models.project import Project
from app.models.project_document import ProjectDocument
from app.models.user import User
from app.models.project_member import ProjectMember
from app.features.users.repository import search_users

from app.features.projects.schema import (
    ProjectCreate,
    ProjectDocumentCreate,
    ProjectDocumentStatusUpdate,
    ProjectUpdate,
    ProjectDocumentStatus,
)

from app.features.projects.repository import (
    create_project,
    get_projects,
    get_project_by_id,
    create_project_documents,
    get_project_document,
    update_project_document,
    delete_project_document,
    update_project,
    delete_project,
    get_project_summary,
    get_project_document_by_id,
    get_project_members,
    get_project_member,
    create_project_member,
    delete_project_member,
)

from app.features.projects.access import (
    LAPRES_ONLY_ROLES,
    can_access_project_category,
    can_manage_project,
    forbid_project_access,
    is_project_member,
    managed_project_query,
    require_project_access,
    require_project_category,
    visible_project_query,
)

from app.features.projects.utils import generate_document_id, resolve_project_file


def build_project_response(
    project: Project,
    current_user: User,
    *,
    manage: bool = False,
):
    member = is_project_member(project, current_user)
    manager = can_manage_project(project, current_user)
    documents = project.documents
    if manage and not manager:
        documents = [doc for doc in documents if doc.created_by == current_user.id]

    return {
        "id": project.id,
        "category": project.category,
        "project": project.project,
        "creator": project.creator,
        "created_at": project.created_at,
        "documents": documents,
        "members": build_project_members_response(project) if member or manager else [],
        "is_member": member,
    }


def build_project_members_response(project: Project):
    return [
        {
            "id": member.id,
            "user_id": member.user_id,
            "name": member.user.name,
            "email": member.user.email,
        }
        for member in project.project_members
    ]


def search_project_member_candidates(
    db: Session, project_id: str, keyword: str, current_user: User
):
    project = get_project_or_404(db, project_id)
    require_project_category(current_user, project.category)
    if project.created_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only project owner can search for members",
        )

    keyword = keyword.strip()
    if len(keyword) < 2:
        return []
    filters = [
        ~exists().where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == User.id,
        )
    ]
    if project.category != "lapres":
        filters.append(User.role.notin_(LAPRES_ONLY_ROLES))
    return search_users(db, keyword, filters=filters)


def add_project_member_service(
    db: Session,
    project_id: str,
    user_id: int,
    current_user: User,
):
    project = get_project_or_404(
        db=db,
        project_id=project_id,
    )

    # Hanya creator project yang boleh
    # menambahkan member
    require_project_category(current_user, project.category)
    if project.created_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only project owner can add members",
        )

    # Pastikan user yang akan ditambahkan memang ada
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Akun pengguna tidak aktif.",
        )
    if not can_access_project_category(user, project.category):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Pengguna tidak memiliki akses ke kategori proyek ini.",
        )

    # Jangan boleh duplicate
    existing_member = get_project_member(
        db=db,
        project_id=project.id,
        user_id=user.id,
    )

    duplicate_message = "User is already a project member"
    if existing_member:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=duplicate_message,
        )

    member = ProjectMember(
        project_id=project.id,
        user_id=user.id,
    )

    try:
        project_member = create_project_member(db=db, member=member)
    except IntegrityError as exc:
        db.rollback()
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        if constraint != "uq_project_member":
            raise
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=duplicate_message,
        ) from exc

    return {
        "id": project_member.id,
        "user_id": project_member.user_id,
        "name": project_member.user.name,
        "email": project_member.user.email,
    }


def get_project_members_service(
    db: Session,
    project_id: str,
    current_user: User,
):
    project = get_project_or_404(
        db=db,
        project_id=project_id,
    )

    require_project_access(project, current_user)
    if not can_manage_project(project, current_user) and not is_project_member(project, current_user):
        forbid_project_access()
    members = get_project_members(
        db=db,
        project_id=project.id,
    )

    return [
        {
            "id": member.id,
            "user_id": member.user_id,
            "name": member.user.name,
            "email": member.user.email,
        }
        for member in members
    ]


def create_project_service(
    db: Session,
    payload: ProjectCreate,
    current_user: User,
):

    require_project_category(current_user, payload.category)
    now = datetime.now(timezone.utc)

    project = Project(
        id=str(uuid4()),
        category=payload.category,
        project=payload.project,
        created_by=current_user.id,
        created_at=now,
    )

    project.project_members = [ProjectMember(user_id=current_user.id)]

    project.documents = [
        ProjectDocument(
            id=str(uuid4()),
            document_id=generate_document_id(doc.document_id),
            document=doc.document,
            file_path=doc.file_path,
            status="NEW",
            created_at=now,
            created_by=current_user.id,
        )
        for doc in payload.documents
    ]

    project = create_project(
        db=db,
        project=project,
    )

    return build_project_response(
        project=project,
        current_user=current_user,
    )


def get_projects_service(
    db: Session,
    category: str,
    current_user: User,
    *,
    manage: bool = False,
):
    require_project_category(current_user, category)
    query = managed_project_query(db, current_user) if manage else visible_project_query(db, current_user)
    projects = get_projects(query, category)

    return [
        build_project_response(
            project=project,
            current_user=current_user,
            manage=manage,
        )
        for project in projects
    ]


def get_project_document_by_id_service(
    db: Session,
    document_id: str,
    current_user: User,
):
    project_document = get_project_document_by_id(
        db=db,
        document_id=document_id,
    )

    if not project_document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project document not found",
        )

    require_project_access(project_document.project, current_user)
    return project_document


def get_project_or_404(
    db: Session,
    project_id: str,
    *,
    for_update: bool = False,
):
    project = get_project_by_id(
        db=db,
        project_id=project_id,
        for_update=for_update,
    )

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    return project


def get_project_document_or_404(
    db: Session,
    project_id: str,
    document_id: str,
):
    document = get_project_document(
        db=db,
        project_id=project_id,
        document_id=document_id,
    )

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    return document


def get_project_detail_service(
    db: Session,
    project_id: str,
    current_user: User,
):
    project = get_project_or_404(
        db=db,
        project_id=project_id,
    )

    require_project_access(project, current_user)
    return build_project_response(
        project=project,
        current_user=current_user,
    )


def add_document_to_project_service(
    db: Session,
    project_id: str,
    payload: list[ProjectDocumentCreate],
    current_user: User,
):
    project = get_project_or_404(
        db=db,
        project_id=project_id,
    )

    require_project_access(project, current_user)
    now = datetime.now(timezone.utc)

    documents = [
        ProjectDocument(
            id=str(uuid4()),
            project_id=project.id,
            document_id=generate_document_id(doc.document_id),
            document=doc.document,
            file_path=doc.file_path,
            status="NEW",
            created_at=now,
            created_by=current_user.id,
        )
        for doc in payload
    ]

    return create_project_documents(
        db=db,
        documents=documents,
    )


def update_project_document_status_service(
    db: Session,
    project_id: str,
    document_id: str,
    payload: ProjectDocumentStatusUpdate,
    current_user: User,
):
    document = get_project_document_or_404(
        db=db,
        project_id=project_id,
        document_id=document_id,
    )

    require_project_access(document.project, current_user)
    if document.created_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only document owner can change document status",
        )

    current_status = document.status
    new_status = payload.status.value

    allowed_transition = {
        ProjectDocumentStatus.ON_PROGRESS.value: [
            ProjectDocumentStatus.FINISHED.value,
        ],
        ProjectDocumentStatus.FINISHED.value: [],
    }

    if current_status not in allowed_transition:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Status {current_status} cannot be changed",
        )

    if new_status not in allowed_transition[current_status]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot change status from {current_status} to {new_status}",
        )

    document.status = new_status

    return update_project_document(
        db=db,
        document=document,
    )


def delete_project_document_service(
    db: Session,
    project_id: str,
    document_id: str,
    current_user: User,
    force: bool = False,
):
    document = get_project_document_or_404(
        db=db,
        project_id=project_id,
        document_id=document_id,
    )

    require_project_access(document.project, current_user)
    if document.creator.id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only document owner can delete document",
        )

    has_comments = db.query(
        exists().where(Comment.document_id == document.document_id)
    ).scalar()

    if has_comments and not force:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Dokumen masih memiliki komentar",
                "has_comments": True,
                "can_force_delete": True,
            },
        )

    resolve_project_file(document.file_path)
    delete_project_document(
        db=db,
        document=document,
    )

    return {"message": "Project document berhasil dihapus"}


def update_project_service(
    db: Session,
    project_id: str,
    payload: ProjectUpdate,
    current_user: User,
):
    project = get_project_or_404(
        db=db,
        project_id=project_id,
    )

    require_project_category(current_user, project.category)
    if current_user.role != "admin" and project.created_by != current_user.id:
        forbid_project_access()

    if payload.category is not None:
        require_project_category(current_user, payload.category)
        project.category = payload.category

    if payload.project is not None:
        project.project = payload.project

    project = update_project(
        db=db,
        project=project,
    )

    return build_project_response(
        project=project,
        current_user=current_user,
    )


def delete_project_service(
    db: Session,
    project_id: str,
    current_user: User,
    force: bool = False,
):
    project = get_project_or_404(
        db=db,
        project_id=project_id,
        for_update=True,
    )

    require_project_category(current_user, project.category)
    if current_user.role != "admin" and project.created_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only project owner can delete project",
        )

    document_count = len(project.documents)

    if document_count > 0 and not force:
        raise HTTPException(
            status_code=409,
            detail={
                "message": f"Project masih memiliki {document_count} dokumen",
                "document_count": document_count,
                "can_force_delete": True,
            },
        )

    for document in project.documents:
        resolve_project_file(document.file_path)
    delete_project(
        db=db,
        project=project,
    )

    return {
        "message": "Project berhasil dihapus",
    }


def get_project_summary_service(
    db: Session,
    current_user: User,
):
    return get_project_summary(
        db=db,
        projects=visible_project_query(db, current_user),
    )


def finish_project_document_service(
    db: Session,
    document_id: str,
    current_user: User,
):

    document = (
        db.query(ProjectDocument)
        .filter(ProjectDocument.document_id == document_id)
        .first()
    )

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    require_project_access(document.project, current_user)
    if document.created_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only document owner can finish document",
        )

    document.status = ProjectDocumentStatus.FINISHED.value

    db.commit()
    db.refresh(document)

    return document


def remove_project_member_service(
    db: Session,
    project_id: str,
    user_id: int,
    current_user: User,
):
    project = get_project_or_404(
        db=db,
        project_id=project_id,
    )

    # Hanya creator project yang boleh menghapus member
    require_project_category(current_user, project.category)
    if project.created_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only project owner can remove members",
        )

    # Creator tidak boleh dihapus dari project member
    if user_id == project.created_by:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Project owner cannot be removed from project members",
        )

    member = get_project_member(
        db=db,
        project_id=project.id,
        user_id=user_id,
    )

    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project member not found",
        )

    delete_project_member(
        db=db,
        member=member,
    )

    return {
        "message": "Project member berhasil dihapus",
    }
