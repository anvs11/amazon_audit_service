from typing import Generator
from database.base import SessionLocal

def get_db() -> Generator:
    """Зависимость для получения сессии БД"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
