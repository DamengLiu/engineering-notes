from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from app.core.config import settings

url = URL.create("mysql+pymysql", username=settings.db_user, password=settings.db_password,
                 host=settings.db_host, port=settings.db_port, database=settings.db_name)
engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 3, "read_timeout": 3, "write_timeout": 3})
SessionLocal = sessionmaker(bind=engine)

class Base(DeclarativeBase):
    pass

def get_session():
    with SessionLocal() as session:
        try:
            yield session
        except Exception:
            session.rollback()
            raise
