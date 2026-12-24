import os
from datetime import datetime
from typing import ClassVar

from sqlalchemy import ForeignKey, UniqueConstraint, create_engine
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)


def get_db():
    with Session() as db:
        yield db


class Base(DeclarativeBase):
    type_annotation_map: ClassVar = {datetime: TIMESTAMP(timezone=True)}


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    leetcode: Mapped[str]
    next_sync: Mapped[datetime] = mapped_column(index=True)
    stats: Mapped[dict | None] = mapped_column(JSONB)
    last_sync: Mapped[datetime | None]
    sync_status: Mapped[str] = mapped_column(default="Waiting for first sync")


class Problem(Base):
    __tablename__ = "problems"
    __table_args__ = (UniqueConstraint("user_id", "slug", name="one_problem_per_user"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    slug: Mapped[str]
    title: Mapped[str]
    topic: Mapped[str | None]
    needed_hint: Mapped[bool | None]
    solved_at: Mapped[datetime]
    due: Mapped[datetime]
    stage: Mapped[int] = mapped_column(default=0)
