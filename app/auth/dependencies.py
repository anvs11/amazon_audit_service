from fastapi import Request, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional

from database.session import get_db
from database.models import User
from auth.utils import verify_session_token


async def get_current_user(
        request: Request,
        db: Session = Depends(get_db)
) -> User:
    """
    Извлекает пользователя из подписанной cookie 'session'
    """
    token = request.cookies.get("session")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Cookie"},
        )

    user_id = verify_session_token(token)
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session"
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive"
        )

    return user

async def get_optional_user(
        request: Request,
        db: Session = Depends(get_db)
) -> Optional[User]:
    """
    Возвращает User, если cookie 'session' валидна.
    Возвращает None, если cookie нет или невалидна.

    Используется для эндпоинтов, доступных и анонимам, и авторизованным.
    """
    token = request.cookies.get("session")
    if not token:
        return None

    user_id = verify_session_token(token)
    if not user_id:
        return None

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        return None

    return user
