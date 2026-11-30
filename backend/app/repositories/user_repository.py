"""User persistence operations repository layer."""

import uuid

from sqlmodel import Session, col, delete, func, select

from app.core.security import get_password_hash, verify_password
from app.dto.request.user import UserCreate, UserUpdate
from app.entities.item import Item
from app.entities.role import Role
from app.entities.user import User

DUMMY_HASH = "$argon2id$v=19$m=65536,t=3,p=4$MjQyZWE1MzBjYjJlZTI0Yw$YTU4NGM5ZTZmYjE2NzZlZjY0ZWY3ZGRkY2U2OWFjNjk"


def get_user_by_email(*, session: Session, email: str) -> User | None:
    return session.exec(
        select(User).where(func.lower(User.email) == email.lower().strip())
    ).first()


def create_user(*, session: Session, user_create: UserCreate) -> User:
    norm_email = str(user_create.email).lower().strip()
    update_data = {
        "hashed_password": get_password_hash(user_create.password),
        "email": norm_email,
    }
    if user_create.role == Role.ADMIN or user_create.is_superuser:
        update_data["role"] = Role.ADMIN
        update_data["is_superuser"] = True
    db_obj = User.model_validate(
        user_create, update=update_data
    )
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def update_user(*, session: Session, db_user: User, user_in: UserUpdate) -> User:
    user_data = user_in.model_dump(exclude_unset=True)
    extra_data = {}
    should_invalidate_tokens = False

    if "password" in user_data:
        password = user_data["password"]
        extra_data["hashed_password"] = get_password_hash(password)
        should_invalidate_tokens = True

    if "role" in user_data:
        if user_data["role"] == Role.ADMIN:
            extra_data["is_superuser"] = True
        if user_data["role"] != db_user.role:
            should_invalidate_tokens = True
    elif "is_superuser" in user_data:
        if user_data["is_superuser"]:
            extra_data["role"] = Role.ADMIN
        if user_data["is_superuser"] != db_user.is_superuser:
            should_invalidate_tokens = True

    if "is_active" in user_data and user_data["is_active"] != db_user.is_active:
        should_invalidate_tokens = True

    if should_invalidate_tokens:
        extra_data["token_version"] = (db_user.token_version or 1) + 1

    db_user.sqlmodel_update(user_data, update=extra_data)
    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return db_user


def authenticate(*, session: Session, email: str, password: str) -> User | None:
    user = get_user_by_email(session=session, email=email)
    if not user:
        verify_password(password, DUMMY_HASH)
        return None
    verified, updated_hash = verify_password(password, user.hashed_password)
    if not verified:
        return None
    if updated_hash:
        user.hashed_password = updated_hash
        session.add(user)
        session.commit()
        session.refresh(user)
    return user


class UserRepository:
    """Repository handling all database operations for User entity."""

    def list(self, session: Session, *, skip: int = 0, limit: int = 100) -> tuple[list[User], int]:
        count = session.exec(select(func.count()).select_from(User)).one()
        users = session.exec(
            select(User).order_by(col(User.created_at).desc()).offset(skip).limit(limit)
        ).all()
        return list(users), count

    def get_by_id(self, session: Session, user_id: uuid.UUID) -> User | None:
        return session.get(User, user_id)

    def get_by_email(self, session: Session, email: str) -> User | None:
        return get_user_by_email(session=session, email=email)

    def exists_by_email(self, session: Session, email: str) -> bool:
        return session.exec(select(User.id).where(User.email == email)).first() is not None

    def save(self, session: Session, user: User) -> User:
        session.add(user)
        session.commit()
        session.refresh(user)
        return user

    def delete(self, session: Session, user: User, *, include_owned_items: bool = False) -> None:
        if include_owned_items:
            session.exec(delete(Item).where(col(Item.owner_id) == user.id))
        session.delete(user)
        session.commit()

    def create(self, session: Session, user: UserCreate) -> User:
        return create_user(session=session, user_create=user)

    def update(self, session: Session, entity: User, values: UserUpdate) -> User:
        return update_user(session=session, db_user=entity, user_in=values)

    def authenticate(self, session: Session, email: str, password: str) -> User | None:
        return authenticate(session=session, email=email, password=password)


user_repository = UserRepository()
