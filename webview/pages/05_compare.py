import streamlit as st
import pandas as pd

from client import client
from state import save_day0_data
from utils.audit_selector import select_day0_audit
from utils.report import generate_compare_report, download_report_button

st.title("⚖️ A/B-тест карточек товара")
st.markdown("Сравните два готовых варианта карточки и выберите лучший для запуска.")
st.caption("💡 Стоимость: 2 аудита Day-0 (по 5$ каждый)")

st.divider()

st.subheader("🅰️ Вариант A")

# Даём выбор: взять из истории или ввести с нуля
source_a = st.radio(
    "Источник варианта A:",
    ["📚 Из истории аудитов", "✍️ Ввести с нуля"],
    horizontal=True,
    key="source_a"
)

if source_a == "📚 Из истории аудитов":
    selected_a = select_day0_audit(page_key="compare_a")
    if selected_a is None:
        st.stop()
    payload_a = selected_a["full_product_data"]
    st.session_state["compare_payload_a"] = payload_a
    st.success(f"✅ Загружен аудит #{selected_a['id']}: {payload_a['title'][:50]}")
    with st.expander("👀 Посмотреть данные варианта A", expanded=False):
        st.json(payload_a)
else:
    with st.form("form_a"):
        payload_a = {
            "title": st.text_input("Название", key="a_title"),
            "description": st.text_area("Описание", height=120, key="a_desc"),
            "price": st.number_input("Цена ($)", min_value=0.0, value=49.99, key="a_price"),
            "store": st.text_input("Магазин", value="Apple", key="a_store"),
            "num_images": st.number_input("Кол-во фото", min_value=0, value=3, step=1, key="a_imgs"),
        }
        if st.form_submit_button("✅ Принять вариант A"):
            st.session_state["compare_payload_a"] = payload_a
            st.rerun()

    if "compare_payload_a" in st.session_state:
        payload_a = st.session_state["compare_payload_a"]
        st.success(f"✅ Вариант A принят: {payload_a['title'][:50]}")

st.divider()

# ==========================================
# ВАРИАНТ B: всегда ручной ввод (альтернатива)
# ==========================================
st.subheader("🅱️ Вариант B (альтернатива)")

with st.form("form_b"):
    payload_b = {
        "title": st.text_input("Название", key="b_title", placeholder="Например, альтернативный заголовок от нейросети"),
        "description": st.text_area("Описание", height=120, key="b_desc", placeholder="Альтернативное описание..."),
        "price": st.number_input("Цена ($)", min_value=0.0, value=49.99, key="b_price"),
        "store": st.text_input("Магазин", value="Apple", key="b_store"),
        "num_images": st.number_input("Кол-во фото", min_value=0, value=3, step=1, key="b_imgs"),
    }
    submitted_b = st.form_submit_button("✅ Принять вариант B")

if submitted_b:
    st.session_state["compare_payload_b"] = payload_b
    st.rerun()

if "compare_payload_b" in st.session_state:
    payload_b = st.session_state["compare_payload_b"]
    st.success(f"✅ Вариант B принят: {payload_b['title'][:50]}")

st.divider()

# ==========================================
# КНОПКА СРАВНЕНИЯ
# ==========================================
can_compare = "compare_payload_a" in st.session_state and "compare_payload_b" in st.session_state

if can_compare:
    payload_a = st.session_state["compare_payload_a"]
    payload_b = st.session_state["compare_payload_b"]

    if st.button("🔍 Сравнить варианты ($10)", type="primary", use_container_width=True):
        with st.spinner("🧠 Оцениваем оба варианта моделью Day-0..."):
            resp = client.compare(payload_a, payload_b)

        if resp.status_code == 200:
            data = resp.json()
            st.session_state["last_compare"] = {
                "payload_a": payload_a, "payload_b": payload_b,
                "result_a": data["result_a"], "result_b": data["result_b"],
            }
            st.rerun()
        elif resp.status_code == 402:
            st.error("💸 Недостаточно средств. Пополните баланс.")
            st.page_link("pages/02_account.py", label="Перейти к пополнению", icon="💳")
        else:
            st.error(f"Ошибка API ({resp.status_code}): {resp.text}")
else:
    st.info("👆 Заполните оба варианта, чтобы активировать сравнение.")

st.caption("💰 Стоимость: **$10** — два аудита Day-0 + запись победителя в историю")
# ==========================================
# РЕНДЕР РЕЗУЛЬТАТОВ (из session_state)
# ==========================================
if "last_compare" in st.session_state:
    lc = st.session_state["last_compare"]
    payload_a, payload_b = lc["payload_a"], lc["payload_b"]
    ja, jb = lc["result_a"], lc["result_b"]

    def health_score(p):
        return round(max(0, min(100, p["hit"] * 100 - p["flop"] * 20 + 30)), 1)

    sa = health_score(ja["probabilities"])
    sb = health_score(jb["probabilities"])

    st.divider()
    st.subheader("🏆 Результаты сравнения")

    # --- Общий вердикт ---
    if sa > sb + 3:
        winner, winner_name = "A", "Вариант A"
        winner_payload, winner_result = payload_a, ja
        st.success(f"🥇 **Победитель: {winner_name}** (Index {sa}/100 против {sb}/100, разница {sa - sb:+.1f})")
    elif sb > sa + 3:
        winner, winner_name = "B", "Вариант B"
        winner_payload, winner_result = payload_b, jb
        st.success(f"🥇 **Победитель: {winner_name}** (Index {sb}/100 против {sa}/100, разница {sb - sa:+.1f})")
    else:
        formal = "A" if sa >= sb else "B"
        winner, winner_name = formal, f"Вариант {formal}"
        winner_payload, winner_result = (payload_a, ja) if formal == "A" else (payload_b, jb)
        st.warning(
            f"🤝 **Варианты практически равноценны** (Δ {abs(sa - sb):.1f} — разница незначительна). "
            f"Формальный лидер: **{winner_name}** — он записан в историю. "
            "Чтобы получить явного победителя, усильте описание, цену или фото одного из вариантов."
        )

    # --- Метрики обеих ---
    m1, m2, m3 = st.columns(3)
    m1.metric("Вариант A", f"{sa}/100")
    m2.metric("Вариант B", f"{sb}/100")
    m3.metric("Δ (B − A)", f"{sb - sa:+.1f}")

    # --- Детальное сравнение в две колонки ---
    st.divider()
    ca, cb = st.columns(2)

    for col, name, j, payload in [
        (ca, "A", ja, payload_a),
        (cb, "B", jb, payload_b)
    ]:
        with col:
            st.markdown(f"### Вариант {name}")
            with st.container(border=True):
                st.markdown(f"**{payload['title'][:60]}**")
                st.markdown(f"💰 Цена: **${payload['price']:.2f}** · 📸 Фото: **{payload['num_images']}**")

            st.markdown(f"**Вердикт:** {j['verdict']}")
            p = j["probabilities"]
            st.markdown(
                f"🎯 Хит: **{p['hit']*100:.1f}%** · "
                f"📊 Стабильный: **{p['stable']*100:.1f}%** · "
                f"📉 Провал: **{p['flop']*100:.1f}%**"
            )

            st.markdown("**Ключевые факторы:**")
            for f in j["top_factors"]:
                icon = "✅" if f["impact"] == "positive" else "⚠️" if f["impact"] == "negative" else "ℹ️"
                st.write(f"{icon} {f['feature']}: {f['value']}")

    # --- КНОПКА СОХРАНЕНИЯ ПОБЕДИТЕЛЯ ---
        if winner:
            st.divider()
            st.subheader("💾 Применить победителя")
            st.info(
                f"🏆 Победитель ({winner_name}) **уже записан в историю аудитов**. "
                f"Кнопка ниже делает его текущей карточкой для Week-2, What-If и Price Scan."
            )
            if st.button(
                    f"💾 Сделать {winner_name} текущей карточкой",
                    type="primary",
                    use_container_width=True
            ):
                save_day0_data(day0_input=winner_payload, day0_result=winner_result)
                st.session_state["compare_saved_msg"] = (
                    f"✅ {winner_name} установлен текущей карточкой для Week-2, What-If и Price Scan."
                )
                st.rerun()

        if "compare_saved_msg" in st.session_state:
            st.success(st.session_state["compare_saved_msg"])

    # --- СКАЧИВАНИЕ ПАСПОРТА ---
    st.divider()
    report_md = generate_compare_report(
        st.session_state['user']['email'],
        "Day-0 A/B-тест",
        ja, jb,
        payload_a, payload_b
    )
    download_report_button(report_md, "compare_ab")
