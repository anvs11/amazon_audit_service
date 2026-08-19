import streamlit as st
import pandas as pd

from client import client
from utils.audit_selector import select_day0_audit
from utils.report import generate_pricecenter_report, download_report_button

if "user" not in st.session_state:
    st.switch_page("pages/01_auth.py")
    st.stop()

st.title("💲 Ценовой центр")
st.markdown("Модельная сетка цен + контекст рынка = осознанное решение.")

def nearest_score(df, price):
    return float(df.iloc[(df["price"] - price).abs().argsort()[:1]]["health_score"].values[0])

def model_corridor(df, quality=0.9):
    good = df[df["health_score"] >= df["health_score"].max() * quality]
    return float(good["price"].min()), float(good["price"].max())

selected = select_day0_audit(page_key="pricescan")
if selected is None:
    st.stop()

inp = selected["full_product_data"]
res = selected["full_day0_result"]
st.info(f"📦 Товар: **{inp['title']}** · Текущая цена: **${inp['price']:.2f}**")

price_range = st.slider("Диапазон сканирования (±% от текущей цены)", 10, 50, 30, 5)

if st.button("🔍 Построить ценовой центр", type="primary"):
    with st.spinner("🧠 Сканируем цены и ищем похожие товары на рынке..."):
        scan_resp = client.price_scan(inp, price_range / 100.0)
        mb_resp = client.market_benchmark(res.get("product_embedding", []))
    if scan_resp.status_code == 200:
        st.session_state["last_pricescan"] = {
            "inp": inp,
            "scan": scan_resp.json(),
            "mb": mb_resp.json() if mb_resp.status_code == 200 else None,
        }
        st.rerun()
    elif scan_resp.status_code == 402:
        st.error("💸 Недостаточно средств. Пополните баланс в Личном кабинете.")
        st.page_link("pages/02_account.py", label="Перейти к пополнению", icon="💳")
    else:
        st.error(f"Ошибка API ({scan_resp.status_code}): {scan_resp.text}")

st.caption("💰 Стоимость: **$3** — включает 13 расчётов модели + анализ 50 похожих товаров на рынке")

# ================= РЕНДЕР ИЗ session_state =================
if "last_pricescan" in st.session_state:
    data = st.session_state["last_pricescan"]
    inp, scan, mb = data["inp"], data["scan"], data["mb"]
    df = pd.DataFrame(scan["results"])

    if df.empty:
        st.warning("Не удалось построить сетку цен. Попробуйте другой диапазон.")
        st.stop()

    current_price = float(inp["price"])
    best_row = df.loc[df["health_score"].idxmax()]
    cur_score = nearest_score(df, current_price)

    # ---------- БЛОК A: МОДЕЛЬ ----------
    st.divider()
    st.subheader("🤖 Модель: потенциал в зависимости от цены")
    c1, c2 = st.columns(2)
    c1.metric("Ваша цена", f"${current_price:.2f}", f"Score: {cur_score:.1f}/100")
    c2.metric("Пик модели", f"${best_row['price']:.2f}", f"Score: {best_row['health_score']:.1f}/100")

    st.line_chart(df.set_index("price")[["health_score"]], use_container_width=True)

    df_disp = pd.DataFrame({
        "Цена": [f"${p:.2f}" for p in df["price"]],
        "Индекс потенциала": [f"{s:.1f}" for s in df["health_score"]],
        "Хит %": [f"{h:.1f}" for h in df["hit_proba"]],
        "Провал %": [f"{f:.1f}" for f in df["flop_proba"]],
    })

    def hl_row(row):
        best_price_str = f"${best_row['price']:.2f}"
        return ["background-color: #d4edda"] * len(row) if row["Цена"] == best_price_str else [""] * len(row)


    st.dataframe(
        df_disp.style.map(lambda v: "background-color: #d4edda" if v == f"${best_row['price']:.2f}" else "",
                          subset=["Цена"]),
        use_container_width=True,
        hide_index=True
    )
    m_lo, m_hi = model_corridor(df)

    # ---------- БЛОК B: РЫНОК ----------
    mkt_lo = mkt_hi = None
    st.divider()
    st.subheader("🌍 Рынок: почём продаются похожие товары")
    if mb:
        m1, m2, m3 = st.columns(3)
        m1.metric("Медиана цены похожих", f"${mb['median_price_all']:.2f}")
        m2.metric("Медиана цены ХИТОВ", f"${mb['median_price_hits']:.2f}" if mb["median_price_hits"] else "—")
        m3.metric("Доля хитов среди похожих", f"{mb['hit_rate']:.0f}%")
        if mb["p25_price_hits"] is not None:
            mkt_lo, mkt_hi = mb["p25_price_hits"], mb["p75_price_hits"]
            st.caption(f"💎 Коридор цен хитов: **\${mkt_lo:.2f} – \${mkt_hi:.2f}**")
        with st.expander("👀 Топ-5 похожих товаров"):
            for item in mb["top_similar"]:
                st.write(f"{'🏆' if item['is_hit'] else '📦'} {item['title']} — **${item['price']:.2f}**")
    else:
        st.caption("Рыночные данные не загружены — показана только модельная оценка.")

    # ---------- БЛОК C: ВЕРДИКТ ----------
    st.divider()
    st.subheader("🎯 Вердикт ценового центра")

    # Инсайт о плоской кривой
    score_spread = df["health_score"].max() - df["health_score"].min()
    if score_spread < 2:
        st.info(
            f"📉 Модель слабо реагирует на цену этого товара (разброс Score всего {score_spread:.1f}). "
            "Главный рычаг роста — описание, фото и отзывы, а не цена."
        )

    if mkt_lo is not None:
        lo = max(m_lo, mkt_lo)
        hi = min(m_hi, mkt_hi)
        if lo <= hi:
            verdict = f"💎 Золотой коридор: \${lo:.2f} – \${hi:.2f} — сильные цены и по модели, и по рынку хитов."
            st.success(verdict)
        else:
            verdict = (f"⚖️ Коридоры не пересекаются. Модель: \${m_lo:.2f}–\${m_hi:.2f}; "
                       f"хиты рынка: \${mkt_lo:.2f}–\${mkt_hi:.2f}. "
                       "Если маржа позволяет — приближайтесь к рынку; если бренд сильный — держите цену модели.")
            st.warning(verdict)

        if current_price > mkt_hi:
            st.error(f"💰 Ваша цена ${current_price:.2f} ВЫШЕ коридора хитов — риск потерять объём.")
        elif current_price < mkt_lo:
            st.info(f"💰 Ваша цена ${current_price:.2f} НИЖЕ коридора хитов — недополучаете маржу.")
        else:
            st.success(f"✅ Ваша цена ${current_price:.2f} внутри рыночного коридора хитов.")
    else:
        verdict = f"🤖 Коридор модели: ${m_lo:.2f} – ${m_hi:.2f}. Рыночные данные не загружены — вердикт только по модели."
        st.info(verdict)

    # ---------- БЛОК D: ПАСПОРТ ----------
    st.divider()

    # Собираем вердикт-строку для паспорта (совпадает с тем, что показал UI)
    if mkt_lo is not None:
        if lo <= hi:
            verdict_line = f"💎 Золотой коридор: ${lo:.2f} – ${hi:.2f} — сильные цены и по модели, и по рынку хитов."
        else:
            verdict_line = (f"⚖️ Коридоры не пересекаются. Модель: ${m_lo:.2f}–${m_hi:.2f}; "
                            f"хиты рынка: ${mkt_lo:.2f}–${mkt_hi:.2f}.")
    else:
        verdict_line = f"🤖 Коридор модели: ${m_lo:.2f} – ${m_hi:.2f}. Рыночные данные не загружены."

    if mkt_hi and current_price > mkt_hi:
        verdict_line += f"\n💰 Ваша цена ${current_price:.2f} ВЫШЕ коридора хитов — риск потерять объём."
    elif mkt_lo and current_price < mkt_lo:
        verdict_line += f"\n💰 Ваша цена ${current_price:.2f} НИЖЕ коридора хитов — недополучаете маржу."
    else:
        verdict_line += f"\n✅ Ваша цена ${current_price:.2f} внутри рыночного коридора хитов."

    report_md = generate_pricecenter_report(
        user_email=st.session_state['user']['email'],
        inp=inp,
        scan=scan,
        mb=mb,
        verdict=verdict_line,
    )
    download_report_button(report_md, "price_center")
