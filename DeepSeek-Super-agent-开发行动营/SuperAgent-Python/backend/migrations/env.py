"""Alembic 的迁移入口。先加载模型元数据，再根据是否指定 --sql 选择离线或在线流程。"""

from alembic import context
from app.db.database import Base, engine
# 导入时 Python 会执行模型类定义，将 system_metadata 注册到 Base.metadata。
# 即使下文没有直接使用 models，自动生成迁移时也需要这次导入。
from app.db import models  # noqa: F401

target_metadata = Base.metadata

# alembic upgrade head --sql 只生成 SQL，方便先查看将要执行的语句。
def run_migrations_offline():
    """根据数据库方言生成 SQL，供执行前检查。此分支不连接数据库。"""
    context.configure(url=engine.url, target_metadata=target_metadata, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()

# alembic upgrade head 使用真实连接，根据库中记录的版本执行尚未应用的迁移。
def run_migrations_online():
    """借用真实连接执行迁移。退出 with 时归还连接，具体变更由 versions 中的脚本定义。"""
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
