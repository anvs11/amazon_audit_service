import streamlit as st

from client import client
from state import save_day0_data
from utils.audit_selector import select_day0_audit
from utils.report import generate_whatif_report, download_report_button

st.title("🎚️ What-If симулятор")
st.markdown("Покрутите параметры и посмотрите, как меняется потенциал товара в реальном времени.")

selected = select_day0_audit(page_key="whatif")
if selected is None:
    st.stop()

inp = selected["full_product_data"]
orig_result = selected["full_day0_result"]

if not orig_result:
    st.warning("Для этого аудита не найден результат Day-0. Проведите аудит заново.")
    st.stop()

st.info(f"📦 База: **{inp['title']}**")

with st.form("whatif_form"):
    st.subheader("🎛️ Параметры карточки")

    col1, col2 = st.columns(2)
    with col1:
        title = st.text_input("Название", value=inp['title'])
        price = st.number_input(
            "Цена ($)",
            min_value=0.01,
            max_value=None,
            value=float(inp['price']),
            step=1.0
        )
        store = st.text_input("Магазин", value=inp['store'])

    with col2:
        description = st.text_area("Описание", value=inp['description'], height=120)
        num_images = st.slider("Кол-во фото", 0, 10, int(inp['num_images']))

    submitted = st.form_submit_button("🔮 Пересчитать потенциал", type="primary")

if submitted:
    payload = {
        "title": title,
        "description": description,
        "price": price,
        "store": store,
        "num_images": num_images
    }

    with st.spinner("Модель считает новый прогноз..."):
        response = client.audit_day0(payload)

    if response.status_code == 200:
        st.session_state["last_whatif"] = {
            "payload": payload,
            "result": response.json(),
            "orig_payload": inp,
            "orig_result": orig_result,
        }
        st.session_state.pop("whatif_saved_msg", None)
        st.rerun()
    elif response.status_code == 402:
        st.error("💸 Недостаточно средств. Пополните баланс.")
        st.page_link("pages/02_account.py", label="Перейти к пополнению", icon="💳")
    else:
        st.error(f"Ошибка API ({response.status_code}): {response.text}")

if "last_whatif" in st.session_state:
    lw = st.session_state["last_whatif"]
    payload = lw["payload"]
    result = lw["result"]
    orig_payload = lw["orig_payload"]
    orig_result = lw["orig_result"]

    p_hit = result['probabilities']['hit']
    p_flop = result['probabilities']['flop']
    health_score = round(max(0, min(100, p_hit * 100 - p_flop * 20 + 30)), 1)

    orig_hit = orig_result['probabilities']['hit']
    orig_flop = orig_result['probabilities']['flop']
    orig_score = round(max(0, min(100, orig_hit * 100 - orig_flop * 20 + 30)), 1)
    delta = health_score - orig_score

    c1, c2, c3 = st.columns(3)
    c1.metric("Новый индекс", f"{health_score}/100",
              f"{delta:+.1f}", delta_color="normal" if delta != 0 else "off")
    c2.metric("Шанс Хита", f"{p_hit * 100:.1f}%", f"{(p_hit - orig_hit) * 100:+.1f}%")
    c3.metric("Шанс Провала", f"{p_flop * 100:.1f}%", f"{(p_flop - orig_flop) * 100:+.1f}%")

    if health_score >= 70:
        color, emoji, status = "green", "🟢", "ПОТЕНЦИАЛЬНЫЙ ХИТ"
    elif health_score >= 40:
        color, emoji, status = "orange", "🟡", "СРЕДНЯЧОК"
    else:
        color, emoji, status = "red", "🔴", "ВЫСОКИЙ РИСК ПРОВАЛА"

    if health_score < 40 and delta > 0:
        st.caption(
            f"Ваши правки уже дают {delta:+.1f} пунктов — продолжайте усиливать описание, фото и цену!"
        )
    elif health_score < 40 and delta <= 0:
        st.caption("Стартовая позиция сложная, но факторы ниже подскажут, что именно тянет карточку вниз.")

    st.markdown(f"### {emoji} <span style='color:{color}; font-weight:bold;'>{status}</span>",
                unsafe_allow_html=True)
    st.progress(min(health_score, 100) / 100)

    st.divider()
    st.subheader("💡 Что изменилось:")
    for factor in result['top_factors']:
        icon = "🚀" if factor['impact'] == 'positive' else "⚠️" if factor['impact'] == 'negative' else "ℹ️"
        st.write(f"{icon} **{factor['feature']}:** {factor['value']}")

    st.divider()
    report_md = generate_whatif_report(
        st.session_state['user']['email'],
        orig_payload, payload, orig_result, result
    )
    download_report_button(report_md, "whatif")

    st.divider()

    if st.button("💾 Сохранить как новый вариант карточки", type="secondary"):
        save_day0_data(day0_input=payload, day0_result=result)
        st.session_state["whatif_saved_msg"] = (
            f"✅ Карточка сохранена! Week-2 теперь использует новые данные "
            f"(цена ${payload['price']:.2f}, фото: {payload['num_images']})."
        )
        st.rerun()

    if "whatif_saved_msg" in st.session_state:
        st.success(st.session_state["whatif_saved_msg"])

    st.divider()
    st.subheader("💡 Что это значит")
    if delta > 10:
        st.success(f"🚀 Изменения **сильно улучшили** потенциал ({delta:+.1f}). Примите их!")
    elif delta > 3:
        st.info(f"👍 Изменения улучшили потенциал ({delta:+.1f}). Стоит применить.")
    elif delta > -3:
        st.warning(f"🤷 Изменения почти не повлияли ({delta:+.1f}). Попробуйте другие параметры.")
    else:
        st.error(f"⚠️ Изменения ухудшили потенциал ({delta:+.1f}). Лучше оставьте как было.")
