"""为健康检查和 Alembic 迁移提供数据库引擎，并定义模型共享的基类。"""

from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

# mysql+pymysql 分别指定数据库和 Python 驱动。分字段传入密码，避免特殊字符被当作 URL 分隔符。
url = URL.create(
    "mysql+pymysql",
    username=settings.db_user,
    password=settings.db_password,
    host=settings.db_host,
    port=settings.db_port,
    database=settings.db_name,
)
# 创建引擎时还没有连接 MySQL，所以数据库离线时应用也能启动。
# pool_pre_ping 会在复用旧连接前检查它是否有效，便于数据库重启后重新连接。
engine = create_engine(
    url,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 3, "read_timeout": 3, "write_timeout": 3},
)


# 各模型继承同一个 Base，表定义就会汇集到 Base.metadata，供 Alembic 比对。
class Base(DeclarativeBase):
    """SQLAlchemy 声明式基类。即使类体只有 pass，子类也能继承框架提供的表映射能力。"""

    pass
