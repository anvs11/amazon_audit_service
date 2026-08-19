import streamlit as st

from client import client
from state import save_day0_data
from utils.report import generate_day0_report, download_report_button


st.title("📦 Day-0 Audit: Холодный старт")
st.markdown("Заполните данные о товаре, чтобы получить прогноз потенциала до запуска рекламы.")

with st.form("day0_form"):
    col1, col2 = st.columns(2)
    with col1:
        title = st.text_input("Название товара (Title)", placeholder="Например: SoundMax Pro Wireless Headphones")
        price = st.number_input("Цена ($)", min_value=0.0, value=49.99, step=0.01)
        num_images = st.number_input("Количество фото", min_value=0, value=3)

    with col2:
        store = st.text_input("Название магазина (Store)", placeholder="Например: SoundMax Official")
        description = st.text_area("Описание (Description)", height=150,
                                   placeholder="Опишите ключевые характеристики товара...")

    submitted = st.form_submit_button("🔮 Провести аудит", type="primary", use_container_width=True)

if submitted:
    if not title or not description:
        st.warning("Пожалуйста, заполните Название и Описание.")
    else:
        with st.spinner("🧠 Анализируем карточку (SBERT + CatBoost)..."):
            payload = {
                "title": title,
                "description": description,
                "price": price,
                "store": store if store else "Unknown",
                "num_images": num_images
            }

            response = client.audit_day0(payload)

            if response.status_code == 200:
                result = response.json()
                save_day0_data(day0_input=payload, day0_result=result)
                st.session_state["last_day0"] = {"payload": payload, "result": result}
                st.rerun()
            elif response.status_code == 402:
                st.error("💸 Недостаточно средств на балансе. Пополните баланс в Личном кабинете.")
                st.page_link("pages/02_account.py", label="Перейти к пополнению", icon="💳")
            else:
                st.error(f"Ошибка API ({response.status_code}): {response.text}")

if "last_day0" in st.session_state:
    payload = st.session_state["last_day0"]["payload"]
    result = st.session_state["last_day0"]["result"]

    p_hit = result['probabilities']['hit']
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

    st.success("Аудит завершен!")
    st.divider()

    # UI health score
    st.markdown(
        f"### {emoji} Индекс потенциала товара: <span style='color:{color}; font-weight:bold;'>{health_score}/100</span>",
        unsafe_allow_html=True)
    st.progress(min(health_score, 100) / 100)
    st.markdown(f"**Вердикт:** {status}")

    st.divider()

    st.markdown("📊 **Детализация вероятностей:**")
    c1, c2, c3 = st.columns(3)
    c1.metric("Хит", f"{p_hit * 100:.1f}%")
    c2.metric("Стабильный", f"{result['probabilities']['stable'] * 100:.1f}%")
    c3.metric("Провал", f"{p_flop * 100:.1f}%")

    st.divider()

    st.subheader("🧠 Почему модель так решила (Top-3 фактора):")
    for i, factor in enumerate(result['top_factors'], 1):
        icon = "✅" if factor['impact'] == 'positive' else "⚠️" if factor['impact'] == 'negative' else "ℹ️"
        st.write(f"{i}. {icon} **{factor['feature']}**: {factor['value']}")

    st.divider()

    st.subheader("💡 Actionable Рекомендации:")
    for rec in result['recommendations']:
        st.write(f"• {rec}")

    st.divider()
    report_md = generate_day0_report(
        st.session_state['user']['email'],
        payload,
        result
    )
    download_report_button(report_md, payload['title'])

    st.info("✅ Данные сохранены! Перейдите на вкладку **Week-2 Reality**, чтобы симулировать первые отзывы.")
