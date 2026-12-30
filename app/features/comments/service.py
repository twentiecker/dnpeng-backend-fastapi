from uuid import uuid4
from fastapi import HTTPException, status as http_status
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models.comment import Comment
from app.models.user import User
from app.models.project_document import ProjectDocument
from app.features.projects.access import can_review_document, require_project_access
from app.features.projects.schema import ProjectDocumentStatus
from app.features.comments.schema import (
    ReviewStatus,
    CommentCreate,
    CommentStatusUpdate,
    CommentUpdate,
)
from app.features.comments.repository import (
    create_comment,
    get_comment_by_id,
    get_comments_by_document_id,
    update_comment,
    delete_comment,
)


def require_comment_document(
    db: Session, document_id: str, current_user: User, *, for_update: bool = False
):
    query = db.query(ProjectDocument).filter_by(document_id=document_id)
    if for_update:
        query = query.with_for_update()
    document = query.first()
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    require_project_access(document.project, current_user)
    return document


def require_open_document(document: ProjectDocument):
    if document.status == ProjectDocumentStatus.FINISHED.value:
        raise HTTPException(
            status_code=400, detail="Comment content on finished documents cannot be changed"
        )


def get_writable_comment(
    db: Session, comment_id: str, current_user: User, *, review: bool = False
) -> Comment:
    document_id = db.query(Comment.document_id).filter_by(id=comment_id).scalar()
    if document_id is not None:
        # Lock the document before loading the comment to serialize writes and finishing.
        document = require_comment_document(db, document_id, current_user, for_update=True)
        if not review:
            require_open_document(document)
        comment = get_comment_by_id(db=db, comment_id=comment_id)
        if comment is not None:
            return comment
    raise HTTPException(status_code=404, detail="Comment not found")


def record_status(comment: Comment, status: str, actor: User, *, after_edit: bool = False):
    entry = {
        "status": status,
        "changed_at": datetime.now(timezone.utc).isoformat(),
        "reviewer_id": actor.id,
        "reviewer_name": actor.name,
    }
    if after_edit:
        entry["reason"] = "comment_edited"
    comment.status = status
    comment.status_history = [*(comment.status_history or []), entry]


def create_comment_service(
    db: Session,
    payload: CommentCreate,
    current_user: User,
) -> Comment:

    project_document = require_comment_document(db, payload.document_id, current_user, for_update=True)
    require_open_document(project_document)
    if project_document.status == ProjectDocumentStatus.NEW.value:
        project_document.status = ProjectDocumentStatus.ON_PROGRESS.value

    comment = Comment(
        id=str(uuid4()),
        document_id=payload.document_id,
        page_number=payload.page_number,
        type=payload.type,
        x=payload.x,
        y=payload.y,
        width=payload.width,
        height=payload.height,
        text=payload.text,
        selected_text=payload.selected_text,
        highlight_rects=(
            [rect.model_dump() for rect in payload.highlight_rects]
            if payload.highlight_rects
            else None
        ),
        status=ReviewStatus.NEW.value,
        status_history=[],
        created_by=current_user.id,
        # created_by=current_user.name,
    )

    return create_comment(
        db=db,
        comment=comment,
    )


def get_comment_by_id_service(
    db: Session,
    comment_id: str,
    current_user: User,
) -> Comment:
    comment = get_comment_by_id(
        db=db,
        comment_id=comment_id,
    )

    if not comment:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Comment not found",
        )

    require_project_access(comment.project_document.project, current_user)
    return comment


def get_comments_by_document_id_service(
    db: Session,
    document_id: str,
    current_user: User,
) -> list[Comment]:
    require_comment_document(db, document_id, current_user)
    return get_comments_by_document_id(
        db=db,
        document_id=document_id,
    )


def update_comment_status_service(
    db: Session,
    comment_id: str,
    payload: CommentStatusUpdate,
    current_user: User,
) -> Comment:
    comment = get_writable_comment(db, comment_id, current_user, review=True)
    if not can_review_document(comment.project_document, current_user):
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to change comment status for this document",
        )

    if comment.status == payload.status:
        return comment

    record_status(comment, payload.status, current_user)

    return update_comment(
        db=db,
        comment=comment,
    )


def update_comment_service(
    db: Session,
    comment_id: str,
    payload: CommentUpdate,
    current_user: User,
) -> Comment:

    comment = get_writable_comment(db, comment_id, current_user)
    if comment.created_by != current_user.id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Only comment creator can update comment",
        )

    if comment.text == payload.text:
        return comment

    comment.text = payload.text
    if comment.status == ReviewStatus.APPROVED.value:
        record_status(comment, ReviewStatus.PENDING.value, current_user, after_edit=True)

    return update_comment(
        db=db,
        comment=comment,
    )


def delete_comment_service(
    db: Session,
    comment_id: str,
    current_user: User,
) -> None:
    comment = get_writable_comment(db, comment_id, current_user)
    if comment.created_by != current_user.id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Only comment creator can delete comment",
        )

    delete_comment(
        db=db,
        comment=comment,
    )
