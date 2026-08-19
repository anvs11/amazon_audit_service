import streamlit as st
import pandas as pd

from client import client

me_resp = client.get_me()
if me_resp.status_code == 200:
    st.session_state["user"] = me_resp.json()

user = st.session_state["user"]

st.title("👤 Личный кабинет")

st.subheader("📋 Информация о пользователе")

col_info1, col_info2 = st.columns([2, 1])
with col_info1:
    st.markdown(f"**Email:** {user['email']}")
    st.markdown(f"**User ID:** {user['id']}")
with col_info2:
    st.metric("💰 Текущий баланс", f"${user.get('balance', 0.0):.2f}")

st.divider()

st.subheader("💳 Пополнение баланса")

st.info("💡 Демо-режим: пополнение не требует реальных платежей")

def refresh_user():
    """Обновляет данные пользователя после пополнения."""
    me = client.get_me()
    if me.status_code == 200:
        st.session_state["user"] = me.json()

c1, c2, c3, c4 = st.columns(4)

with c1:
    if st.button("+ $10", use_container_width=True):
        client.recharge(10.0)
        refresh_user()
        st.rerun()

with c2:
    if st.button("+ $50", use_container_width=True):
        client.recharge(50.0)
        refresh_user()
        st.rerun()

with c3:
    if st.button("+ $100", use_container_width=True):
        client.recharge(100.0)
        refresh_user()
        st.rerun()

with c4:
    with st.form("custom_recharge"):
        amount = st.number_input("Своя сумма ($)", min_value=1.0, value=25.0, step=1.0)
        if st.form_submit_button("Пополнить", use_container_width=True):
            client.recharge(amount)
            refresh_user()
            st.rerun()

st.divider()

st.subheader("📜 История транзакций")

if st.button("🔄 Обновить транзакции"):
    st.rerun()

tx_resp = client.get_transactions()
if tx_resp.status_code == 200:
    txs = tx_resp.json()
    if not txs:
        st.info("История пуста. Проведите первый аудит или пополните баланс.")
    else:
        df = pd.DataFrame(txs)
        df['ID'] = df['id']
        df['Дата'] = pd.to_datetime(df['created_at']).dt.strftime('%Y-%m-%d %H:%M')
        df['Сумма'] = df['amount'].apply(lambda x: f"+${x:.2f}" if x > 0 else f"-${abs(x):.2f}")
        df['Тип'] = df['type'].map({
            'recharge': '💳 Пополнение',
            'audit_day0': '📦 Day-0 Аудит',
            'audit_week2': '📊 Week-2 Аудит',
            'compare': '⚖️ A/B-тест',
            'price_scan': '💲 Ценовой центр',
        }).fillna(df['type'])
        df['Описание'] = df['description'].fillna('—')

        st.dataframe(
            df[['ID', 'Сумма', 'Тип', 'Описание', 'Дата']],
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        total_recharged = df[df['amount'] > 0]['amount'].sum()
        total_spent = abs(df[df['amount'] < 0]['amount'].sum())

        m1, m2, m3 = st.columns(3)
        m1.metric("Всего пополнений", f"${total_recharged:.2f}")
        m2.metric("Всего потрачено", f"${total_spent:.2f}")
        m3.metric("Всего транзакций", len(df))
else:
    st.error("Не удалось загрузить историю.")

st.divider()
st.subheader("🚀 Запросить пилот")
st.markdown(
    "Готовы протестировать сервис на своих товарах? "
    "Оставьте заявку - мы свяжемся с вами в течение 1 рабочего дня "
    "и настроим индивидуальный пилот под ваши товары."
)

if st.button("📩 Оставить заявку на пилот", type="secondary", use_container_width=True):
    st.session_state["show_pilot_dialog"] = True
    st.rerun()


@st.dialog("🚀 Запрос пилотного проекта", width="large")
def pilot_dialog():
    user = st.session_state.get("user", {})

    st.markdown(
        f"Заполните форму — наш менеджер свяжется с вами "
        f"для уточнения деталей пилота."
    )

    with st.form("pilot_form"):
        email = st.text_input(
            "Email для связи",
            value=user.get("email", ""),
            placeholder="name@company.com",
            help="Предзаполнен из вашего аккаунта, но можно изменить на рабочий или любой другой"
        )
        name = st.text_input("Ваше имя", placeholder="Иван Иванов")
        phone = st.text_input("Телефон", placeholder="+7 (999) 123-45-67")
        company = st.text_input(
            "Компания / магазин (опционально)",
            placeholder="Например: ООО 'ТехноМаркет'"
        )
        comment = st.text_area(
            "Комментарий (опционально)",
            placeholder="Сколько SKU планируете запустить? "
                      "Какая категория? Есть ли особые требования?",
            height=80
        )

        col1, col2 = st.columns([1, 1])
        with col1:
            submitted = st.form_submit_button(
                "Отправить заявку",
                type="primary",
                use_container_width=True
            )
        with col2:
            cancelled = st.form_submit_button(
                "Отмена",
                use_container_width=True
            )

        if submitted:
            if not name or not phone:
                st.error("Пожалуйста, заполните имя и телефон.")
            else:
                pilot_data = {
                    "user_id": user.get("id"),
                    "email": email,
                    "name": name,
                    "phone": phone,
                    "company": company,
                    "comment": comment,
                }

                try:
                    response = client.request_pilot(pilot_data)
                    if response.status_code == 200:
                        print(f"Заявка на пилот сохранена в БД: {pilot_data}")
                    else:
                        st.error(f"Ошибка сохранения заявки: {response.status_code}")
                except Exception as e:
                    st.error(f"Не удалось сохранить заявку: {e}")

                st.session_state.pop("show_pilot_dialog", None)
                st.session_state["pilot_submitted"] = True
                st.rerun()

        if cancelled:
            st.session_state.pop("show_pilot_dialog", None)
            st.rerun()


if st.session_state.get("show_pilot_dialog"):
    pilot_dialog()

if st.session_state.get("pilot_submitted"):
    st.success(
        "✅ **Спасибо за заявку!**\n\n"
        "Наш менеджер свяжется с вами в течение 1 рабочего дня "
        "для уточнения деталей пилотного проекта."
    )
    st.session_state.pop("pilot_submitted", None)
