from contextlib import asynccontextmanager
from pathlib import Path
import joblib
import pickle
from fastapi import FastAPI
from sentence_transformers import SentenceTransformer
from catboost import CatBoostClassifier

from core.config import get_settings
from database.base import engine, Base
from database.base import SessionLocal
from database.models import User
from core.security import get_password_hash

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()

    # абсолютный путь к артефактам
    artifacts_dir = Path(__file__).parent.parent / "ml" / "artifacts"

    print("Запуск сервиса и инициализация БД")
    Base.metadata.create_all(bind=engine)

    print("Создание демо-пользователя")
    db = SessionLocal()
    try:
        demo_email = "seller@test.com"
        if not db.query(User).filter(User.email == demo_email).first():
            demo_user = User(
                email=demo_email,
                hashed_password=get_password_hash("test1234"),
                balance=100.0
            )
            db.add(demo_user)
            db.commit()
            print("Демо-пользователь создан: seller@test.com / test1234")
    finally:
        db.close()

    try:
        with open(artifacts_dir / "market_embeddings.pkl", 'rb') as f:
            app.state.market_embs = pickle.load(f)
        with open(artifacts_dir / "market_meta.pkl", 'rb') as f:
            app.state.market_meta = pickle.load(f)
        print("Рыночные данные загружены")
    except FileNotFoundError:
        app.state.market_embs = app.state.market_meta = None

    print(f"Загрузка SBERT модели: {settings.SBERT_MODEL}")
    app.state.nlp_model = SentenceTransformer(settings.SBERT_MODEL)

    print("Загрузка PCA моделей")
    app.state.pca_desc = joblib.load(artifacts_dir / "pca_description.pkl")
    app.state.pca_reviews_mean = joblib.load(artifacts_dir / "pca_reviews_mean.pkl")
    app.state.pca_reviews_std = joblib.load(artifacts_dir / "pca_reviews_std.pkl")

    print("Загрузка CatBoost моделей")
    app.state.model_week0 = CatBoostClassifier()
    app.state.model_week0.load_model(str(artifacts_dir / "week0_model.cbm"))

    app.state.model_week2 = CatBoostClassifier()
    app.state.model_week2.load_model(str(artifacts_dir / "week2_model.cbm"))

    print("Все ML-модели успешно загружены в память!")

    yield

    print("Завершение работы сервиса")
