import streamlit as st
from client import client

st.set_page_config(page_title="Amazon Audit Service", page_icon="📦", layout="wide")

auth_page      = st.Page("pages/01_auth.py",          title="Авторизация",         icon="🔐")
home_page      = st.Page("pages/00_home.py",          title="Главная",             icon="🏠")
account_page   = st.Page("pages/02_account.py",       title="Личный кабинет",      icon="💼")
day0_page      = st.Page("pages/03_day0_audit.py",    title="Day-0 Аудит",         icon="📦")
week2_page     = st.Page("pages/04_week2_reality.py", title="Week-2 Reality",      icon="📊")
compare_page   = st.Page("pages/05_compare.py",       title="Сравнение вариантов", icon="⚖️")
whatif_page    = st.Page("pages/06_whatif.py",        title="What-If симулятор",   icon="🧪")
pricescan_page = st.Page("pages/07_price_scan.py",    title="Сканер цены",         icon="📈")

if "user" not in st.session_state:
    nav = st.navigation([auth_page])
else:
    me_resp = client.get_me()
    if me_resp.status_code != 200:
        st.session_state.clear()
        nav = st.navigation([auth_page])
    else:
        st.session_state["user"] = me_resp.json()
        nav = st.navigation([
            home_page,
            account_page,
            day0_page,
            week2_page,
            compare_page,
            whatif_page,
            pricescan_page
        ])

if "user" in st.session_state:
    with st.sidebar:
        st.title("📦 Amazon Audit")
        st.write(f"👤 **{st.session_state['user']['email']}**")
        st.write(f"💰 Баланс: **{st.session_state['user'].get('balance', 0.0):.2f} $**")
        st.divider()
        if st.button("🚪 Выйти"):
            client.logout()
            st.session_state.clear()
            st.rerun()

nav.run()
