from sqlalchemy import text
from sqlmodel import Session, create_engine, select

from app.core.config import settings
from app.dto.request.user import UserCreate
from app.entities.role import Role
from app.entities.user import User
from app.repositories.user_repository import user_repository

engine = create_engine(str(settings.DATABASE_URL), pool_pre_ping=True)


# make sure all SQLModel entities are imported before initializing DB
# otherwise, SQLModel might fail to initialize relationships properly
# for more details: https://github.com/fastapi/full-stack-fastapi-template/issues/28


def init_db(session: Session) -> None:
    # Tables should be created with Alembic migrations
    # But if you don't want to use migrations, create
    # the tables un-commenting the next lines
    from sqlmodel import SQLModel

    # Auto-create newly registered SQLModel tables (e.g. Dataset)
    SQLModel.metadata.create_all(engine)

    # Auto-migrate role column and invalidatedtoken table if already exists in PostgreSQL
    try:
        session.exec(text('ALTER TABLE "user" ADD COLUMN IF NOT EXISTS role VARCHAR(20) DEFAULT \'USER\''))
        session.exec(text('ALTER TABLE "user" ADD COLUMN IF NOT EXISTS phone_number VARCHAR(20)'))
        session.exec(text('ALTER TABLE "user" ADD COLUMN IF NOT EXISTS dob DATE'))
        session.exec(text('ALTER TABLE "user" ADD COLUMN IF NOT EXISTS token_version INTEGER DEFAULT 1'))
        session.exec(text('CREATE UNIQUE INDEX IF NOT EXISTS uq_user_email_lower ON "user" (lower(email))'))
        session.exec(text('UPDATE "user" SET token_version = 1 WHERE token_version IS NULL'))
        session.exec(text('UPDATE "user" SET role = \'ADMIN\' WHERE is_superuser = true AND (role IS NULL OR role = \'USER\')'))
        session.exec(text('CREATE TABLE IF NOT EXISTS invalidatedtoken (id VARCHAR(64) PRIMARY KEY, expiry_time TIMESTAMP WITH TIME ZONE NOT NULL, created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW())'))
        session.exec(text('CREATE TABLE IF NOT EXISTS permissions (name VARCHAR(100) PRIMARY KEY, description VARCHAR(255))'))
        session.exec(text('CREATE TABLE IF NOT EXISTS roles (name VARCHAR(50) PRIMARY KEY, description VARCHAR(255))'))
        session.exec(text('CREATE TABLE IF NOT EXISTS role_permissions (role_name VARCHAR(50) REFERENCES roles(name) ON DELETE CASCADE, permission_name VARCHAR(100) REFERENCES permissions(name) ON DELETE CASCADE, PRIMARY KEY(role_name, permission_name))'))
        session.exec(text('CREATE TABLE IF NOT EXISTS user_roles (user_id UUID REFERENCES "user"(id) ON DELETE CASCADE, role_name VARCHAR(50) REFERENCES roles(name) ON DELETE CASCADE, PRIMARY KEY(user_id, role_name))'))
        session.commit()
    except Exception:
        session.rollback()

    # Seed Default Granular Permissions for RBAC architecture
    from app.entities.permission import Permission, RoleEntity, RolePermissionLink, UserRoleLink

    default_perms = [
        ("USER_READ", "Xem danh sách và thông tin người dùng"),
        ("USER_CREATE", "Tạo tài khoản người dùng mới"),
        ("USER_UPDATE", "Cập nhật thông tin người dùng"),
        ("USER_DELETE", "Xóa tài khoản người dùng"),
        ("DATASET_READ", "Xem và tải về các tập dữ liệu"),
        ("DATASET_UPLOAD", "Tải lên tệp dữ liệu phân tích mới"),
        ("DATASET_DELETE", "Xóa tập dữ liệu"),
        ("ANALYTICS_EXECUTE", "Chạy mô hình AI, phân cụm và dự báo tài chính"),
        ("REPORT_EXPORT", "Xuất báo cáo Giám đốc và biểu đồ PDF/Excel"),
        ("ADMIN_ACCESS", "Toàn quyền quản trị hệ thống"),
    ]
    for perm_name, desc in default_perms:
        if not session.get(Permission, perm_name):
            session.add(Permission(name=perm_name, description=desc))
    session.commit()

    # Seed Default Roles
    default_roles = {
        "ADMIN": ("Quản trị viên toàn quyền hệ thống", [p[0] for p in default_perms]),
        "USER": ("Người dùng doanh nghiệp chuẩn", ["DATASET_READ", "DATASET_UPLOAD", "ANALYTICS_EXECUTE", "REPORT_EXPORT"]),
        "MANAGER": ("Quản lý dữ liệu và phân tích", ["USER_READ", "DATASET_READ", "DATASET_UPLOAD", "DATASET_DELETE", "ANALYTICS_EXECUTE", "REPORT_EXPORT"]),
    }
    for r_name, (r_desc, r_perms) in default_roles.items():
        role_obj = session.get(RoleEntity, r_name)
        if not role_obj:
            role_obj = RoleEntity(name=r_name, description=r_desc)
            session.add(role_obj)
            session.commit()
        for p_name in r_perms:
            link = session.get(RolePermissionLink, (r_name, p_name))
            if not link:
                session.add(RolePermissionLink(role_name=r_name, permission_name=p_name))
    session.commit()

    user = session.exec(
        select(User).where(User.email == settings.FIRST_SUPERUSER)
    ).first()
    if not user:
        user_in = UserCreate(
            email=settings.FIRST_SUPERUSER,
            password=settings.FIRST_SUPERUSER_PASSWORD,
            role=Role.ADMIN,
            is_superuser=True,
        )
        user = user_repository.create(session, user_in)
    elif user.role != Role.ADMIN or not user.is_superuser:
        user.role = Role.ADMIN
        user.is_superuser = True
        session.add(user)
        session.commit()

    # Link Superuser to ADMIN role in UserRoleLink
    if user:
        admin_link = session.get(UserRoleLink, (user.id, "ADMIN"))
        if not admin_link:
            session.add(UserRoleLink(user_id=user.id, role_name="ADMIN"))
            session.commit()
