from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Query, Session

from app.models.project import Project
from app.models.project_document import ProjectDocument
from app.models.user import User


LAPRES_ONLY_ROLES = frozenset({"lapres", "dnp"})


def project_category(user: User) -> str | None:
    return "lapres" if user.role in LAPRES_ONLY_ROLES else None


def forbid_project_access():
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")


def require_project_category(user: User, category: str):
    if not can_access_project_category(user, category):
        forbid_project_access()


def can_access_project_category(user: User, category: str) -> bool:
    allowed = project_category(user)
    return allowed is None or category == allowed


def require_project_access(project: Project, user: User):
    require_project_category(user, project.category)


def is_project_member(project: Project, user: User) -> bool:
    return any(member.user_id == user.id for member in project.project_members)


def can_review_document(document: ProjectDocument, user: User) -> bool:
    project = document.project
    return can_access_project_category(user, project.category) and (
        user.role == "admin"
        or document.created_by == user.id
        or project.created_by == user.id
        or is_project_member(project, user)
    )


def can_manage_project(project: Project, user: User) -> bool:
    return user.role == "admin" or project.created_by == user.id


def visible_project_query(db: Session, user: User) -> Query:
    query = db.query(Project)
    category = project_category(user)
    if category is not None:
        query = query.filter(Project.category == category)
    return query


def managed_project_query(db: Session, user: User) -> Query:
    query = visible_project_query(db, user)
    if user.role == "admin":
        return query
    return query.filter(or_(
        Project.created_by == user.id,
        Project.documents.any(ProjectDocument.created_by == user.id),
    ))
