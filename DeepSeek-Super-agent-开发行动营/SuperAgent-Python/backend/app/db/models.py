"""表结构的 Python 表达。修改类定义后仍要生成并检查迁移脚本，再将变更应用到数据库。"""

from datetime import datetime

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

# 导入时会把聊天表注册到 Base.metadata，迁移工具和测试建库都从这里取得表定义。
from app.db import chat as chat
from app.db import tasks as tasks
from app.db.database import Base


# 这个类描述表的当前结构，实际建表由 migrations/versions 下的迁移脚本完成。
class SystemMetadata(Base):
    """一条记录保存一个唯一键及对应的文本值。映射类描述表，类的实例对应行。"""

    __tablename__ = "system_metadata"
    id: Mapped[int] = mapped_column(primary_key=True)
    # Mapped[str] 表示实例的 key 是字符串，mapped_column 描述数据库列的长度和约束。
    key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    # 插入时省略 created_at，MySQL 会用数据库当前时间填充。
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
