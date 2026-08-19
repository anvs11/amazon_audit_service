from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from core.config import get_settings

settings = get_settings()
serializer = URLSafeTimedSerializer(
    secret_key=settings.SECRET_KEY,
    salt="amazon-audit-session"
)

def create_session_token(user_id: int) -> str:
    """Подписываем user_id"""
    return serializer.dumps(str(user_id))

def verify_session_token(token: str) -> int | None:
    """Проверяем подпись и срок жизни"""
    try:
        user_id_str = serializer.loads(token, max_age=settings.SESSION_MAX_AGE)
        return int(user_id_str)
    except (BadSignature, SignatureExpired):
        return None
