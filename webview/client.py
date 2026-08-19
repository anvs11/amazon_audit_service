import requests
import streamlit as st
import os

API_URL = os.getenv("API_URL", "http://localhost:8080")

class APIClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.base_url = API_URL
        if "cookies" in st.session_state:
            self.session.cookies.update(st.session_state["cookies"])

    def _request(self, method: str, endpoint: str, **kwargs):
        self.session.cookies.clear()
        if "cookies" in st.session_state:
            self.session.cookies.update(st.session_state["cookies"])
        url = f"{self.session.base_url}{endpoint}"
        try:
            response = self.session.request(method, url, **kwargs)
            if response.cookies:
                st.session_state["cookies"] = requests.utils.dict_from_cookiejar(response.cookies)
            return response
        except requests.exceptions.ConnectionError:
            st.error("❌ Не удалось подключиться к серверу.")
            st.stop()

    def login(self, email: str, password: str):
        return self._request("POST", "/auth/login", json={"email": email, "password": password})

    def register(self, email: str, password: str):
        return self._request("POST", "/auth/register", json={"email": email, "password": password})

    def get_me(self):
        return self._request("GET", "/auth/me")

    def logout(self):
        self._request("POST", "/auth/logout")
        if "cookies" in st.session_state: del st.session_state["cookies"]
        if "user" in st.session_state: del st.session_state["user"]

    def audit_day0(self, data: dict):
        return self._request("POST", "/audit/day0", json=data)

    def audit_week2(self, data: dict):
        return self._request("POST", "/audit/week2", json=data)

    def recharge(self, amount: float):
        return self._request("POST", "/billing/recharge", json={"amount": amount})

    def get_transactions(self):
        return self._request("GET", "/billing/transactions")

    def get_history(self):
        return self._request("GET", "/audit/history")

    def price_scan(self, day0_data: dict, price_range: float = 0.3):
        return self._request("POST", "/audit/price-scan", json={
            "day0_data": day0_data,
            "price_range": price_range
        })

    def market_benchmark(self, product_embedding: list):
        return self._request("POST", "/audit/market-benchmark",
                             json={"product_embedding": product_embedding})

    def compare(self, payload_a: dict, payload_b: dict):
        return self._request("POST", "/audit/compare",
                             json={"payload_a": payload_a, "payload_b": payload_b})

    def request_pilot(self, data: dict):
        return self._request("POST", "/pilot/request", json=data)

client = APIClient()
