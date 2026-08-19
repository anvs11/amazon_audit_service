from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database.session import get_db
from database.models import User, Transaction
from core.security import get_password_hash, verify_password
from auth.utils import create_session_token
from auth.dependencies import get_current_user
from schemas.auth import UserRegister, UserLogin, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut)
def register(data: UserRegister, db: Session = Depends(get_db)):
    """Регистрация и хэширование пароля через passlib"""
    user = User(
        email=data.email,
        hashed_password=get_password_hash(data.password),
        balance=100.0,
        is_active=True
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Email already registered")
    db.refresh(user)

    welcome_tx = Transaction(
        user_id=user.id,
        amount=100.0,
        type="recharge",
        description="Приветственный бонус"
    )
    db.add(welcome_tx)
    db.commit()

    return user


@router.post("/login")
def login(data: UserLogin, response: Response, db: Session = Depends(get_db)):
    """
    Логин -> set_cookie 'session' (httponly, signed).
    После этого Swagger и Streamlit автоматически шлют эту куку
    """
    user = db.query(User).filter(User.email == data.email).first()
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Invalid credentials")

    token = create_session_token(user.id)
    response.set_cookie(
        key="session",
        value=token,
        httponly=True,
        max_age=3600 * 12,
        samesite="lax",
        secure=False
    )
    return {"status": "ok", "user_id": user.id, "email": user.email}


@router.post("/logout")
def logout(response: Response):
    """Удаляем куку -> разлогин"""
    response.delete_cookie(key="session")
    return {"status": "ok"}


@router.get("/me", response_model=UserOut)
def read_me(current_user: User = Depends(get_current_user)):
    """Проверка: кто я? (для Swagger/Streamlit)"""
    return current_user
