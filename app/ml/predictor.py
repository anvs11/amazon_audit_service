import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
from ml.features import clean_text, compute_day0_features

CLASS_NAMES_RU = {0: "Провал", 1: "Среднячок", 2: "Потенциальный хит"}

def _to_dataframe(features_dict: dict, feature_names: list):
    """Собирает DataFrame: store - строка (категория CatBoost), остальное — float"""
    row = {}
    for name in feature_names:
        val = features_dict.get(name, 0.0)
        row[name] = str(val) if name == "store" else float(val)
    return pd.DataFrame([row])

def predict_day0(
        app_state,
        title: str,
        description: str,
        price: float,
        store: str,
        num_images: int
) -> dict:
    # 1. Очистка и базовые фичи
    features_dict, combined_text = compute_day0_features(title, description, price, store, num_images)

    # 2. SBERT + PCA
    embedding = app_state.nlp_model.encode([combined_text], normalize_embeddings=True)[0]
    nlp_components = app_state.pca_desc.transform([embedding])[0]

    # 3. Добавляем NLP фичи
    for i in range(32):
        features_dict[f'nlp_sbert_{i}'] = float(nlp_components[i])

    day0_feature_names = [
        'log_price', 'has_price', 'num_images', 'title_length', 'desc_length',
        'has_exclamation', 'is_minimalist_desc', 'store', 'store_freq'
    ] + [f'nlp_sbert_{i}' for i in range(32)]

    X = _to_dataframe(features_dict, day0_feature_names)

    probs = app_state.model_week0.predict_proba(X)[0]
    pred_class = int(np.argmax(probs))

    # генерация рекомендаций для Day-0
    recommendations = []
    if features_dict['desc_length'] < 150:
        recommendations.append("⚠️ Описание слишком короткое. Расширьте его до 150+ символов, добавив ключевые характеристики.")
    else:
        recommendations.append("✅ Длина описания хорошая.")

    if features_dict['has_exclamation'] == 0:
        recommendations.append("💡 Добавьте эмоциональные триггеры (восклицательные знаки) в заголовок или описание.")

    if num_images < 3:
        recommendations.append("📸 Добавьте минимум 3 фото товара для повышения доверия.")

    return {
        "verdict": CLASS_NAMES_RU[pred_class],
        "probabilities": {"hit": float(probs[2]), "stable": float(probs[1]), "flop": float(probs[0])},
        "top_factors": [
            {"feature": "Длина описания", "value": f"{features_dict['desc_length']} симв.", "impact": "positive" if features_dict['desc_length'] > 150 else "negative"},
            {"feature": "Эмоциональные триггеры", "value": "Есть" if features_dict['has_exclamation'] else "Нет", "impact": "positive" if features_dict['has_exclamation'] else "negative"},
            {"feature": "Количество фото", "value": str(num_images), "impact": "positive" if num_images >= 3 else "negative"}
        ],
        "recommendations": recommendations,
        "product_embedding": embedding.tolist()
    }


def predict_week2(
        app_state,
        day0_data: dict,
        product_embedding: list,
        reviews: list,
        week2_stats: dict
) -> dict:
    features_dict, _ = compute_day0_features(
        title=day0_data["title"],
        description=day0_data["description"],
        price=day0_data["price"],
        store=day0_data["store"],
        num_images=day0_data.get("num_images", 0)
    )

    # пропускаем готовый эмбеддинг через PCA описания
    nlp_components = app_state.pca_desc.transform([product_embedding])[0]
    for i in range(32):
        features_dict[f'nlp_sbert_{i}'] = float(nlp_components[i])

    # добавляем поведенческие признаки Week-2
    rc = week2_stats.get("week2_review_count") or len(reviews)
    avg_rating = week2_stats.get("week2_avg_rating") or (sum(r["rating"] for r in reviews) / len(reviews) if reviews else 0)

    features_dict['week2_review_count'] = rc
    features_dict['week2_avg_rating'] = avg_rating
    features_dict['week2_emotion_count'] = sum(1 for r in reviews if '!' in r["text"])
    features_dict['price_x_week2_reviews'] = features_dict['log_price'] * rc

    # дополнительные фичи
    ratings = [r["rating"] for r in reviews]
    features_dict['week2_rating_std'] = float(np.std(ratings)) if len(ratings) > 1 else 0.0
    features_dict['week2_text_len_avg'] = float(np.mean([len(r["text"]) for r in reviews])) if reviews else 0.0
    features_dict['week2_review_velocity'] = rc / 14.0
    features_dict['week2_5_star_ratio'] = float(sum(1 for r in reviews if r["rating"] == 5.0) / len(reviews)) if reviews else 0.0

    # добавляем 24 NLP-признака отзывов (PCA mean + std)
    review_texts = [clean_text(r["text"]) for r in reviews] if reviews else [""]
    review_embs = app_state.nlp_model.encode(review_texts, normalize_embeddings=True)

    review_mean = np.mean(review_embs, axis=0)
    review_std = np.std(review_embs, axis=0) if len(review_embs) > 1 else np.zeros(384)

    mean_pca = app_state.pca_reviews_mean.transform([review_mean])[0]
    std_pca = app_state.pca_reviews_std.transform([review_std])[0]

    for i in range(16):
        features_dict[f'review_sbert_mean_{i}'] = float(mean_pca[i])
    for i in range(8):
        features_dict[f'review_sbert_std_{i}'] = float(std_pca[i])

    day0_feature_names = [
        'log_price', 'has_price', 'num_images', 'title_length', 'desc_length',
        'has_exclamation', 'is_minimalist_desc', 'store', 'store_freq'
    ] + [f'nlp_sbert_{i}' for i in range(32)]

    week2_feature_names = [
        'week2_review_count', 'week2_avg_rating', 'week2_rating_std',
        'week2_text_len_avg', 'week2_emotion_count', 'week2_review_velocity',
        'price_x_week2_reviews', 'week2_5_star_ratio'
    ] + [f'review_sbert_mean_{i}' for i in range(16)] \
      + [f'review_sbert_std_{i}' for i in range(8)]

    all_feature_names = day0_feature_names + week2_feature_names

    X = _to_dataframe(features_dict, all_feature_names)

    probs = app_state.model_week2.predict_proba(X)[0]
    pred_class = int(np.argmax(probs))

    # cosine similarity
    prod_emb_array = np.array(product_embedding).reshape(1, -1)
    mean_review_emb = np.mean(review_embs, axis=0).reshape(1, -1)
    cos_sim = float(cosine_similarity(prod_emb_array, mean_review_emb)[0][0])

    if cos_sim >= 0.7:
        sem_text = f"отзывы подтверждают описание (сходство {cos_sim:.2f})"
    elif cos_sim >= 0.5:
        sem_text = f"отзывы частично расходятся с описанием (сходство {cos_sim:.2f})"
    else:
        sem_text = f"покупатели пишут о том, чего нет в описании (сходство {cos_sim:.2f})"

    recommendations = _generate_recommendations(cos_sim, avg_rating, rc, reviews)
    aspect_analysis = analyze_aspects(reviews)

    return {
        "verdict": CLASS_NAMES_RU[pred_class],
        "probabilities": {"hit": float(probs[2]), "stable": float(probs[1]), "flop": float(probs[0])},
        "top_factors": [
            {"feature": "Скорость отзывов", "value": f"{rc / 14:.2f} в день",
             "impact": "positive" if rc > 3 else "neutral"},
            {"feature": "Доля 5 звезд", "value": f"{features_dict['week2_5_star_ratio'] * 100:.0f}%",
             "impact": "positive" if features_dict['week2_5_star_ratio'] > 0.7 else "neutral"},
            {"feature": "Семантика отзывов", "value": sem_text,
             "impact": "positive" if cos_sim >= 0.7 else ("neutral" if cos_sim >= 0.5 else "negative")}
        ],
        "cosine_similarity": cos_sim,
        "recommendations": recommendations,
        "aspect_analysis": aspect_analysis
    }


def _generate_recommendations(cos_sim: float, avg_rating: float, rc: int, reviews: list) -> list:
    recs = []
    if cos_sim > 0.75:
        recs.append("✅ Отзывы полностью подтверждают описание. Товар соответствует ожиданиям покупателей!")
    elif cos_sim < 0.6:
        recs.append("⚠️ Покупатели обращают внимание на аспекты, которых нет в описании. Дополните карточку!")

    if avg_rating >= 4.5 and rc >= 3:
        recs.append("🚀 Увеличьте бюджет на рекламу на 20-30% — товар отлично 'заходит' аудитории.")

    all_text = " ".join([r["text"].lower() for r in reviews])
    if "тяжел" in all_text or "heavy" in all_text:
        recs.append("💡 В отзывах упоминается вес. Добавьте в описание фразу 'лёгкий и компактный', чтобы снять возражения.")
    if "медлен" in all_text or "slow" in all_text or "тормоз" in all_text:
        recs.append("💡 Есть жалобы на скорость работы. Уточните технические характеристики в описании.")

    if not recs:
        recs.append("Продолжайте собирать отзывы и мониторить динамику рейтинга.")

    return recs


# аспектный анализ отзывов для электроники
ASPECTS_ELECTRONICS = {
    "🔋 Батарея": ["battery", "батаре", "charge", "заряд", "power", "питан", "life", "last"],
    "🔊 Звук": ["sound", "звук", "audio", "bass", "бас", "volume", "громк", "loud", "clear"],
    "⚖️ Вес/Размер": ["heavy", "тяжел", "weight", "вес", "light", "легк", "compact", "компакт", "big", "small", "size"],
    "🌡️ Нагрев": ["heat", "греет", "hot", "горяч", "warm", "тепл", "overheat"],
    "📶 Связь": ["bluetooth", "wifi", "connect", "коннект", "соединен", "drop", "обрыв", "pair", "disconnect"],
    "🎨 Качество сборки": ["quality", "качеств", "build", "сборк", "cheap", "дешев", "flimsy", "хлипк", "durable",
                          "прочн"]
}


def analyze_aspects(reviews: list) -> list:
    """Анализирует отзывы по ключевым аспектам электроники"""
    if not reviews:
        return []

    results = []
    total_reviews = len(reviews)

    for aspect, keywords in ASPECTS_ELECTRONICS.items():
        mentions = []
        for review in reviews:
            text = review['text'].lower()
            if any(kw in text for kw in keywords):
                mentions.append(review)

        if mentions:
            avg_rating = sum(r['rating'] for r in mentions) / len(mentions)
            if avg_rating >= 4.0:
                sentiment = "🟢 Позитивный"
            elif avg_rating >= 3.0:
                sentiment = "🟡 Нейтральный"
            else:
                sentiment = "🔴 Негативный"

            results.append({
                "aspect": aspect,
                "mentions": len(mentions),
                "share": round(len(mentions) / total_reviews * 100, 1),
                "avg_rating": round(avg_rating, 1),
                "sentiment": sentiment
            })

    # сортируем по частоте упоминаний
    return sorted(results, key=lambda x: x['mentions'], reverse=True)
