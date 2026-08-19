import streamlit as st

from client import client

def select_day0_audit(page_key: str):
    """Единый селектор Day-0 аудита из истории БД. Возвращает dict или None."""
    st.subheader("📚 Выбор аудита для анализа")

    cache_key = f"{page_key}_history_cache"

    if cache_key not in st.session_state or not st.session_state[cache_key]:
        resp = client.get_history()
        if resp.status_code == 200:
            st.session_state[cache_key] = resp.json()
        else:
            st.error(f"❌ Не удалось загрузить историю: {resp.status_code}")
            st.session_state[cache_key] = []

    history = st.session_state[cache_key]

    if not history:
        st.warning("📭 История пуста. Проведите Day-0 аудит и нажмите «🔄 Обновить».")
        if st.button("🔄 Обновить", key=f"{page_key}_refresh"):
            st.session_state.pop(cache_key, None)
            st.rerun()
        return None

    labels = [
        f"#{a['id']} {a['title'][:38]} — {a.get('verdict', '?')} "
        f"(${a['price']:.0f}, {a['created_at'][:10]})"
        + (f" · {a['full_product_data']['_source']}" if a.get('full_product_data', {}).get('_source') else "")
        for a in history
    ]
    chosen = st.selectbox("Какой товар анализировать?", options=labels, key=f"{page_key}_sel")
    selected = history[labels.index(chosen)]

    col_refresh, col_info = st.columns([1, 4])
    with col_refresh:
        if st.button("🔄 Обновить", key=f"{page_key}_refresh"):
            st.session_state.pop(cache_key, None)
            st.rerun()
    with col_info:
        st.caption(f"ID аудита: #{selected['id']} | Магазин: {selected['store']} | Цена: ${selected['price']:.2f}")

    return selected
