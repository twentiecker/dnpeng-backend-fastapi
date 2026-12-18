from sqlalchemy.orm import Session
from app.models.files import Files


def get_all_files(db: Session, categories: frozenset[str] | None = None):
    query = db.query(Files)
    if categories is not None:
        query = query.filter(Files.jenis_file.in_(categories))
    return query.all()


def get_files_category(category: str, db: Session):
    return db.query(Files).filter(Files.jenis_file == category).all()


def save(db: Session, data: dict):
    file = Files(**data)
    db.add(file)
    db.commit()
    db.refresh(file)
    return file
