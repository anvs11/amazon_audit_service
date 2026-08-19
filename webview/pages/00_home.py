import streamlit as st

from client import client

me_resp = client.get_me()
if me_resp.status_code == 200:
    st.session_state["user"] = me_resp.json()

user = st.session_state["user"]

st.title(f"👋 Добро пожаловать, {user['email'].split('@')[0]}!")
st.markdown("### 🚀 Amazon Audit Service — сквозной аудит товаров электроники")
st.caption("От холодного старта до первых отзывов. Превращаем данные в решения.")

st.divider()

st.subheader("📊 Ваша статистика")

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("💰 Баланс", f"${user.get('balance', 0.0):.2f}")
with col2:
    history_resp = client.get_history()
    total_audits = len(history_resp.json()) if history_resp.status_code == 200 else 0
    st.metric("📦 Всего аудитов", total_audits)
with col3:
    tx_resp = client.get_transactions()
    txs = tx_resp.json() if tx_resp.status_code == 200 else []
    recharges = sum(1 for tx in txs if tx['type'] == 'recharge')
    st.metric("💳 Пополнений", recharges)
with col4:
    week2_count = sum(1 for tx in txs if tx['type'] == 'audit_week2')
    st.metric("📊 Week-2 проверок", week2_count)

st.divider()

st.subheader("🛠️ Что умеет сервис")

c1, c2, c3 = st.columns(3)

with c1:
    st.markdown("### 📦 Day-0 Аудит")
    st.markdown("""
    **Холодный старт** — оценка потенциала товара ДО запуска рекламы.

    - Анализ карточки (название, описание, цена)
    - 41 ML-признак + Sentence-BERT
    - Индекс потенциала (0-100)
    - Actionable рекомендации
    """)
    if st.button("🚀 Начать Day-0 аудит", key="go_day0", use_container_width=True):
        st.switch_page("pages/03_day0_audit.py")

with c2:
    st.markdown("### 📊 Week-2 Reality")
    st.markdown("""
    **Проверка реальностью** — как отзывы меняют прогноз.

    - Анализ 73 признаков (Day-0 + отзывы)
    - Аспектный анализ отзывов
    - Cosine Similarity с описанием
    - Обновлённые рекомендации
    """)
    if st.button("🔮 Перейти к Week-2", key="go_week2", use_container_width=True):
        st.switch_page("pages/04_week2_reality.py")

with c3:
    st.markdown("### 🎛️ Инструменты")
    st.markdown("Дополнительные возможности для глубокого анализа:")
    st.markdown("""
    - ⚖️ Сравнение вариантов карточки
    - 🎚️ What-If сценарии «а что если»
    - 💲 Коридор оптимальной цены
    - 💼 Баланс и история транзакций
    """)

    tool = st.selectbox(
        "Какой инструмент открыть?",
        ["⚖️ Сравнение вариантов", "🎚️ What-If симулятор", "💲 Сканер оптимальной цены", "💼 Личный кабинет"],
        key="tool_select"
    )

    if st.button("🔓 Открыть инструмент", key="go_tool", use_container_width=True):
        mapping = {
            "⚖️ Сравнение вариантов": "pages/05_compare.py",
            "🎚️ What-If симулятор": "pages/06_whatif.py",
            "💲 Сканер оптимальной цены": "pages/07_price_scan.py",
            "💼 Личный кабинет": "pages/02_account.py",
        }
        st.switch_page(mapping[tool])

st.divider()

with st.expander("ℹ️ Как устроен сервис?"):
    st.markdown("""
    ### 🔬 Техническая основа

    **Модели:**
    - 🤖 **Day-0**: CatBoost на 41 признаке (базовые фичи + SBERT + PCA)
    - 🤖 **Week-2**: CatBoost на 73 признаках (Day-0 + поведенческие + NLP отзывов)
    - 🧠 **Sentence-BERT** (all-MiniLM-L6-v2) для семантического анализа

    **Аспектный анализ** автоматически определяет ключевые темы отзывов электроники:
    🔋 Батарея · 🔊 Звук · ⚖️ Вес · 🌡️ Нагрев · 📶 Связь · 🎨 Качество сборки

    **Монетизация:**
    - Day-0 аудит: $5
    - Week-2 аудит: $10
    - A/B-тест карточек: $10
    - Ценовой центр: $3
    - What-If симулятор: бесплатно
    - Пополнение баланса: бесплатно для демо
    """)
