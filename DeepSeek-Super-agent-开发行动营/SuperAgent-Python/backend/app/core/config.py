"""应用配置入口。启动时先看 Settings 的默认值和环境变量，再看 db.database 如何使用 settings。"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# __file__ 指向当前文件。parents 从 0 开始，依次是 core、app、backend、项目根目录。
# 这样从不同目录启动服务或执行迁移，都能找到同一份 .env。
ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """集中声明服务需要的配置及其类型。运行时在 protocol.Config 中继承它并补充 Agent 专属字段。"""

    # 以 db_port 为例，依次取环境变量 DB_PORT、.env 中的 DB_PORT、默认值 3307。
    # Pydantic 按 int 注解转换并校验端口，extra="ignore" 允许 .env 包含 MySQL 专用配置。
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    db_host: str = "127.0.0.1"
    db_port: int = 3307
    db_name: str = "superagent"
    db_user: str = "superagent"
    db_password: str = "local_password"
    log_level: str = "INFO"


# 首次导入模块时读取配置。修改 .env 后需要重启服务才能重新读取。
settings = Settings()
