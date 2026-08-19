import streamlit as st

from client import client

st.title("🔐 Авторизация")

if "user" in st.session_state:
    st.switch_page("pages/00_home.py")

tab1, tab2 = st.tabs(["Вход", "Регистрация"])

with tab1:
    with st.form("login_form"):
        email = st.text_input("Email", placeholder="seller@example.com")
        password = st.text_input("Пароль", type="password")
        submit = st.form_submit_button("Войти", use_container_width=True)

        if submit:
            if not email or not password:
                st.warning("Пожалуйста, заполните все поля.")
            else:
                with st.spinner("Входим в систему..."):
                    response = client.login(email, password)
                    if response.status_code == 200:
                        me_resp = client.get_me()
                        if me_resp.status_code == 200:
                            st.session_state["user"] = me_resp.json()
                            st.success("Успешный вход!")
                            st.rerun()
                        else:
                            st.error("Не удалось получить данные пользователя.")
                    else:
                        st.error(f"Ошибка: {response.json().get('detail', 'Неверные данные')}")

with tab2:
    with st.form("register_form"):
        reg_email = st.text_input("Email", placeholder="seller@example.com")
        reg_password = st.text_input("Пароль", type="password")
        reg_password_confirm = st.text_input("Повторите пароль", type="password")
        reg_submit = st.form_submit_button("Зарегистрироваться", use_container_width=True)

        if reg_submit:
            if not reg_email or not reg_password:
                st.warning("Пожалуйста, заполните все поля.")
            elif reg_password != reg_password_confirm:
                st.error("Пароли не совпадают.")
            elif len(reg_password) < 6:
                st.warning("Пароль должен содержать минимум 6 символов.")
            else:
                with st.spinner("Регистрация..."):
                    response = client.register(reg_email, reg_password)
                    if response.status_code == 200:
                        with st.spinner("Выполняется вход..."):
                            login_resp = client.login(reg_email, reg_password)
                            if login_resp.status_code == 200:
                                me_resp = client.get_me()
                                if me_resp.status_code == 200:
                                    st.session_state["user"] = me_resp.json()
                                    st.success("Регистрация успешна! Добро пожаловать!")
                                    st.rerun()
                                else:
                                    st.warning("Регистрация прошла успешно. Пожалуйста, войдите вручную.")
                            else:
                                st.warning("Регистрация прошла успешно. Пожалуйста, войдите вручную.")
                    else:
                        error_detail = response.json().get('detail', 'Ошибка регистрации')
                        st.error(f"Ошибка: {error_detail}")
