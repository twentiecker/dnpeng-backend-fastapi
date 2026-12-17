from sqlalchemy import BigInteger, Column, DateTime, Integer, String, Text, func, text

from app.db.base import Base


class ProjectFileDeletion(Base):
    __tablename__ = "project_file_deletions"

    id = Column(BigInteger, primary_key=True)
    file_path = Column(String, nullable=False)
    attempts = Column(Integer, nullable=False, server_default=text("0"))
    next_attempt_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
    last_error = Column(Text, nullable=True)
