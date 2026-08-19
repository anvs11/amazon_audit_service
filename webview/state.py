import streamlit as st

def save_day0_data(day0_input: dict, day0_result: dict):
    """Сохраняет данные первого экрана для использования на втором"""
    st.session_state["day0_data"] = {
        "input": day0_input,
        "result": day0_result
    }

def get_day0_data():
    """Возвращает данные Day-0 как dict или None"""
    data = st.session_state.get("day0_data")
    return data if data else None

def clear_day0_data():
    """Очищает данные (например, при начале нового аудита)"""
    if "day0_data" in st.session_state:
        del st.session_state["day0_data"]
