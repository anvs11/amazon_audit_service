import streamlit as st
import pandas as pd

from client import client
from utils.audit_selector import select_day0_audit
from utils.report import generate_week2_report, download_report_button

st.title("📊 Week-2 Reality Check")
st.markdown("Прошло 2 недели. Посмотрим, как реальные отзывы изменили прогноз.")

selected = select_day0_audit(page_key="week2")
if selected is None:
    st.stop()

inp = selected["full_product_data"]
res = selected["full_day0_result"]

if not res:
    st.warning("Для этого аудита не найден результат Day-0. Проведите аудит заново.")
    st.stop()

st.info(f"📦 Анализируемый товар: **{inp['title']}**")

template = pd.DataFrame({
    "text": [
        "Amazing sound quality! Battery lasts forever!",
        "Perfect noise cancelling, very comfortable!",
        "Great headphones but the case is a bit heavy.",
        "Best purchase ever! Highly recommend!",
        "Crystal clear audio, amazing bass!"
    ],
    "rating": [5, 5, 4, 5, 5]
})
with st.expander("📂 Как подготовить файл отзывов (CSV)"):
    st.markdown("**Точный формат:** заголовки `text,rating`, затем строки:")
    st.code(template.to_csv(index=False), language="csv")
    st.caption("💡 В ручном вводе ниже — формат `5: текст`.")

st.download_button(
    "⬇️ Скачать шаблон CSV",
    data=template.to_csv(index=False).encode("utf-8"),
    file_name="reviews_template.csv"
)

st.subheader("🗣️ Тексты отзывов")

review_method = st.radio(
    "Способ ввода:",
    ["📂 Загрузить CSV (рекомендуется)", "✍️ Ввести текстом"],
    horizontal=True,
    key="review_method"
)

ui_reviews = []  # сырой список отзывов (rating может быть None)

def parse_reviews_csv(uploaded_file):
    """Устойчивый парсер: текст может содержать запятые — с кавычками и без"""
    lines = uploaded_file.read().decode("utf-8").strip().splitlines()
    reviews = []
    for line in lines:
        line = line.strip()
        if not line or line.lower().startswith("text,"):
            continue
        idx = line.rfind(",")
        if idx == -1:
            continue
        text = line[:idx].strip().strip('"').strip()
        if not text:
            continue
        try:
            rating = float(line[idx + 1:].strip())
        except ValueError:
            continue
        reviews.append({"text": text, "rating": rating})
    return reviews

if review_method == "📂 Загрузить CSV (рекомендуется)":
    uploaded = st.file_uploader("Выберите CSV файл", type=["csv"])
    if uploaded:
        ui_reviews = parse_reviews_csv(uploaded)
        if ui_reviews:
            st.success(f"✅ Загружено отзывов: {len(ui_reviews)}")
        else:
            st.error("Не удалось распознать ни одного отзыва. Формат строки: `текст,рейтинг`")
else:
    reviews_text = st.text_area(
        "Отзывы",
        height=150,
        value="5: Отличный звук, батарея держит долго!\n4: Хорошее качество, но тяжелый кейс.\n5: Полностью соответствует описанию, рекомендую!",
        key="reviews_text_area"
    )
    for line in reviews_text.split('\n'):
        line = line.strip()
        if not line:
            continue
        if line[0].isdigit() and ':' in line:
            parts = line.split(':', 1)
            try:
                ui_reviews.append({"text": parts[1].strip(), "rating": float(parts[0].strip())})
                continue
            except ValueError:
                pass
        ui_reviews.append({"text": line, "rating": None})  # рейтинг подставим из формы
    if ui_reviews:
        st.caption(f"✍️ Распознано отзывов: {len(ui_reviews)}")   # ← живое превью

st.divider()

with st.form("week2_form"):
    st.subheader("📦 Карточка товара (значения подставлены из Day-0 — можно исправить!)")
    st.caption("Если вы улучшили описание по рекомендациям — впишите новую версию, Week-2 пересчитает признаки с ней.")

    title = st.text_input("Название", value=inp["title"])
    description = st.text_area("Описание", value=inp["description"], height=150)
    price = st.number_input("Цена ($)", min_value=0.0, value=float(inp["price"]))
    store = st.text_input("Магазин", value=inp["store"])
    num_images = st.number_input("Кол-во фото", min_value=0, value=int(inp["num_images"]))

    st.divider()
    st.subheader("📈 Данные за первые 2 недели")
    col1, col2 = st.columns(2)
    with col1:
        review_count = st.number_input("Количество отзывов", min_value=0, value=5)
    with col2:
        avg_rating = st.number_input("Средний рейтинг", min_value=1.0, max_value=5.0, value=4.5, step=0.1)

    submitted = st.form_submit_button("🔮 Обновить прогноз", type="primary", use_container_width=True)

if submitted:
    with st.spinner("🧠 Анализируем семантику отзывов и пересчитываем модель..."):
        final_reviews = [
            {"text": r["text"], "rating": r["rating"] if r["rating"] is not None else avg_rating}
            for r in ui_reviews
        ]
        if not final_reviews and review_count > 0:
            final_reviews = [{"text": "Нет текста отзыва", "rating": avg_rating} for _ in range(review_count)]
        new_day0_data = {
            "title": title,
            "description": description,
            "price": price,
            "store": store,
            "num_images": int(num_images)
        }

        payload = {
            "day0_data": new_day0_data,
            "product_embedding": res.get("product_embedding", []),
            "reviews": final_reviews,
            "week2_review_count": review_count,
            "week2_avg_rating": avg_rating
        }

        response = client.audit_week2(payload)

        if response.status_code == 200:
            st.session_state["last_week2"] = {
                "new_day0_data": new_day0_data,
                "result": response.json(),
                "reviews_count": len(final_reviews),
                "day0_res": res,
            }
            st.rerun()
        elif response.status_code == 402:
            st.error("💸 Недостаточно средств на балансе.")
            st.page_link("pages/02_account.py", label="Перейти к пополнению", icon="💳")
        else:
            st.error(f"Ошибка API ({response.status_code}): {response.text}")

if "last_week2" in st.session_state:
    lw = st.session_state["last_week2"]
    new_day0_data = lw["new_day0_data"]
    result = lw["result"]
    res = lw["day0_res"]

    st.divider()
    st.success("✅ Прогноз обновлён!")

    p_hit = result['probabilities']['hit']
    p_stable = result['probabilities']['stable']
    p_flop = result['probabilities']['flop']

    base_score = p_hit * 100
    flop_penalty = p_flop * 20
    health_score = round(max(0, min(100, base_score - flop_penalty + 30)), 1)

    if health_score >= 70:
        color, emoji, status = "green", "🟢", "ПОТЕНЦИАЛЬНЫЙ ХИТ"
    elif health_score >= 40:
        color, emoji, status = "orange", "🟡", "СРЕДНЯЧОК"
    else:
        color, emoji, status = "red", "🔴", "ВЫСОКИЙ РИСК ПРОВАЛА"

    st.markdown(
        f"### {emoji} Индекс потенциала товара: "
        f"<span style='color:{color}; font-weight:bold;'>{health_score}/100</span>",
        unsafe_allow_html=True
    )
    st.progress(min(health_score, 100) / 100)
    st.markdown(f"**Вердикт:** {status}")

    st.divider()

    st.subheader("📈 Как изменились вероятности")
    old_hit = res['probabilities']['hit']
    new_hit = p_hit
    delta = new_hit - old_hit
    delta_str = f"+{delta * 100:.1f}%" if delta > 0 else f"{delta * 100:.1f}%"

    c1, c2, c3 = st.columns(3)
    c1.metric("Шанс Хита", f"{new_hit * 100:.1f}%", delta=delta_str)
    c2.metric("Шанс Стабильности", f"{p_stable * 100:.1f}%")
    c3.metric("Шанс Провала", f"{p_flop * 100:.1f}%")

    st.divider()

    st.subheader("🧠 Что повлияло на прогноз")
    for factor in result['top_factors']:
        icon = "🚀" if factor['impact'] == 'positive' else "⚠️" if factor['impact'] == 'negative' else "ℹ️"
        st.markdown(f"• {icon} **{factor['feature']}**: {factor['value']}")

    st.divider()

    st.subheader("💡 Actionable Рекомендации")
    for rec in result['recommendations']:
        st.markdown(f"• {rec}")

    if result.get('aspect_analysis'):
        st.divider()
        st.subheader("🔬 Аспектный анализ отзывов")
        st.caption("Что покупатели обсуждают чаще всего и как оценивают")

        df_aspects = pd.DataFrame(result['aspect_analysis'])
        df_display = df_aspects.copy()
        df_display.columns = ['Аспект', 'Упоминаний', 'Доля отзывов (%)', 'Средний рейтинг', 'Тональность']
        df_display['Доля отзывов (%)'] = df_display['Доля отзывов (%)'].round(1)
        df_display['Средний рейтинг'] = df_display['Средний рейтинг'].round(1)

        def color_sentiment(val):
            if '🔴' in str(val): return 'background-color: #ffebee'
            if '🟡' in str(val): return 'background-color: #fff9c4'
            if '🟢' in str(val): return 'background-color: #e8f5e9'
            return ''

        st.dataframe(
            df_display.style.map(color_sentiment, subset=['Тональность']),
            use_container_width=True,
            hide_index=True
        )

    st.divider()
    report_md = generate_week2_report(
        st.session_state['user']['email'],
        new_day0_data,
        res,
        result,
        lw["reviews_count"]
    )
    download_report_button(report_md, new_day0_data['title'])
