from datetime import datetime
from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db.database import Base

# 这个类描述表的当前结构，实际建表由 migrations/versions 下的迁移脚本完成。
class SystemMetadata(Base):
    __tablename__ = "system_metadata"
    id: Mapped[int] = mapped_column(primary_key=True)
    # Mapped[str] 表示实例的 key 是字符串，mapped_column 描述数据库列的长度和约束。
    key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    # 插入时省略 created_at，MySQL 会用数据库当前时间填充。
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
