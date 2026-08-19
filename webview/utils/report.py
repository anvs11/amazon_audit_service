import pandas as pd
from datetime import datetime

def _score_color(score):
    if score >= 70: return "🟢 ПОТЕНЦИАЛЬНЫЙ ХИТ"
    if score >= 40: return "🟡 СРЕДНЯЧОК"
    return "🔴 ВЫСОКИЙ РИСК ПРОВАЛА"

def health_score(p):
    return round(max(0, min(100, p["hit"] * 100 - p["flop"] * 20 + 30)), 1)

def generate_day0_report(user_email: str, inp: dict, result: dict) -> str:
    """Паспорт Day-0 аудита"""
    p = result["probabilities"]
    hs = health_score(p)
    status = _score_color(hs)

    lines = [
        "# 📦 Паспорт аудита: Day-0",
        f"**Дата:** {datetime.now().strftime('%Y-%m-%d %H:%M')}  ",
        f"**Селлер:** {user_email}  ",
        f"**Тип:** Холодный старт (до запуска продаж)",
        "",
        "## 🏷️ Карточка товара",
        f"- **Название:** {inp['title']}",
        f"- **Описание:** {inp['description'][:200]}{'...' if len(inp['description']) > 200 else ''}",
        f"- **Цена:** ${inp['price']:.2f}",
        f"- **Магазин:** {inp['store']}",
        f"- **Фото:** {inp['num_images']} шт.",
        "",
        "## 🔮 Вердикт",
        f"**Индекс потенциала:** {hs}/100  ",
        f"**Статус:** {status}",
        "",
        "## 📊 Вероятности",
        f"- Хит: {p['hit']*100:.1f}%",
        f"- Стабильный: {p['stable']*100:.1f}%",
        f"- Провал: {p['flop']*100:.1f}%",
        "",
        "## 🧠 Ключевые факторы",
    ]
    for f in result.get("top_factors", []):
        lines.append(f"- **{f['feature']}:** {f['value']} ({f['impact']})")

    lines += ["", "## 💡 Рекомендации"]
    for rec in result.get("recommendations", []):
        lines.append(f"- {rec}")

    return "\n".join(lines)


def generate_week2_report(user_email: str, inp: dict, day0_result: dict,
                          week2_result: dict, reviews_count: int) -> str:
    """Паспорт Week-2 аудита"""
    p_w2 = week2_result["probabilities"]
    p_d0 = day0_result["probabilities"]
    hs_w2 = health_score(p_w2)
    status = _score_color(hs_w2)
    delta_hit = (p_w2["hit"] - p_d0["hit"]) * 100

    lines = [
        "# 📊 Паспорт аудита: Week-2 Reality",
        f"**Дата:** {datetime.now().strftime('%Y-%m-%d %H:%M')}  ",
        f"**Селлер:** {user_email}  ",
        f"**Тип:** Проверка после 2 недель продаж",
        f"**Проанализировано отзывов:** {reviews_count}",
        "",
        "## 🏷️ Карточка товара (актуальная версия)",
        f"- **Название:** {inp['title']}",
        f"- **Цена:** ${inp['price']:.2f}",
        f"- **Магазин:** {inp['store']}",
        "",
        "## 🔮 Обновлённый вердикт",
        f"**Индекс потенциала:** {hs_w2}/100  ",
        f"**Статус:** {status}  ",
        f"**Cosine Similarity (описание↔отзывы):** {week2_result.get('cosine_similarity', 0):.2f}",
        "",
        "## 📈 Динамика вероятностей",
        f"| Метрика | Day-0 | Week-2 | Δ |",
        f"|---|---|---|---|",
        f"| Хит | {p_d0['hit']*100:.1f}% | {p_w2['hit']*100:.1f}% | {delta_hit:+.1f}% |",
        f"| Стабильный | {p_d0['stable']*100:.1f}% | {p_w2['stable']*100:.1f}% | |",
        f"| Провал | {p_d0['flop']*100:.1f}% | {p_w2['flop']*100:.1f}% | |",
    ]

    # === Аспектный анализ (идёт ДО факторов) ===
    if week2_result.get("aspect_analysis"):
        lines += [
            "",
            "## 🔬 Аспектный анализ отзывов",
            "| Аспект | Упоминаний | Доля (%) | Ср. рейтинг | Тональность |",
            "|---|---|---|---|---|",
        ]
        for a in week2_result["aspect_analysis"]:
            lines.append(
                f"| {a['aspect']} | {a['mentions']} | {a['share']:.0f} | "
                f"{a['avg_rating']:.1f} | {a['sentiment']} |"
            )

    # === Факторы — ОДИН заголовок, после аспектов ===
    lines += ["", "## 🧠 Что изменило прогноз"]
    for f in week2_result.get("top_factors", []):
        lines.append(f"- **{f['feature']}:** {f['value']} ({f['impact']})")

    lines += ["", "## 💡 Рекомендации"]
    for rec in week2_result.get("recommendations", []):
        lines.append(f"- {rec}")

    return "\n".join(lines)


def generate_compare_report(user_email: str, mode: str,
                            ja: dict, jb: dict,
                            payload_a: dict = None, payload_b: dict = None) -> str:
    """Паспорт сравнения вариантов. Адаптируется под режим Day-0 / Week-2"""
    sa, sb = health_score(ja["probabilities"]), health_score(jb["probabilities"])
    winner = "B" if sb > sa else ("A" if sa > sb else "—")

    is_week2_mode = "Week-2" in mode
    item_label = "Сценарий" if is_week2_mode else "Вариант"

    lines = [
        f"# ⚖️ Отчёт сравнения: {mode}",
        f"**Дата:** {datetime.now().strftime('%Y-%m-%d %H:%M')}  ",
        f"**Селлер:** {user_email}",
        "",
        "## 🏆 Результат",
        f"- **{item_label} A:** {sa}/100",
        f"- **{item_label} B:** {sb}/100",
        f"- **Победитель:** {winner}",
        "",
    ]

    # В Week-2 режиме карточка одна на двоих — выведем её один раз сверху
    if is_week2_mode and payload_a:
        lines += [
            "## 🏷️ Карточка товара (одинаковая для обоих сценариев)",
            f"- **Название:** {payload_a.get('title', '—')}",
            f"- **Цена:** ${payload_a.get('price', 0):.2f}",
            f"- **Магазин:** {payload_a.get('store', '—')}",
            f"- **Фото:** {payload_a.get('num_images', 0)} шт.",
            "",
        ]

    for name, j, p in [("A", ja, payload_a), ("B", jb, payload_b)]:
        lines.append(f"## {item_label} {name}")

        # Для Day-0 выводим параметры карточки каждого варианта
        if not is_week2_mode and p:
            lines.append(f"- **Название:** {p.get('title', '—')}")
            lines.append(f"- **Цена:** ${p.get('price', 0):.2f}")
            lines.append(f"- **Магазин:** {p.get('store', '—')}")
            lines.append(f"- **Фото:** {p.get('num_images', 0)} шт.")

        p_probs = j["probabilities"]
        hs = health_score(p_probs)
        lines.append(f"- **Вердикт:** {j.get('verdict', '—')}")
        lines.append(f"- **Индекс потенциала:** {hs}/100")
        lines.append(f"- **Хит:** {p_probs['hit'] * 100:.1f}% / **Провал:** {p_probs['flop'] * 100:.1f}%")

        # Для Week-2 добавляем cosine similarity
        if is_week2_mode and "cosine_similarity" in j:
            cos = j["cosine_similarity"]
            emoji = "✅" if cos > 0.7 else "⚠️" if cos < 0.5 else "ℹ️"
            lines.append(f"- **{emoji} Совпадение описания с отзывами:** {cos:.2f}")

        lines.append("- **Ключевые факторы:**")
        for f in j.get("top_factors", []):
            lines.append(f"  - {f['feature']}: {f['value']}")

        # Добавляем рекомендации (есть в обоих режимах)
        if j.get("recommendations"):
            lines.append("- **Рекомендации:**")
            for rec in j.get("recommendations", []):
                lines.append(f"  - {rec}")

        lines.append("")

    return "\n".join(lines)

def generate_whatif_report(user_email: str, original: dict, modified: dict,
                           orig_result: dict, new_result: dict) -> str:
    """Паспорт What-If симуляции"""
    hs_orig = health_score(orig_result["probabilities"])
    hs_new = health_score(new_result["probabilities"])
    delta = hs_new - hs_orig

    if delta > 10:
        verdict = f"🚀 Изменения **сильно улучшили** потенциал ({delta:+.1f}). Примите их!"
    elif delta > 3:
        verdict = f"👍 Изменения улучшили потенциал ({delta:+.1f}). Стоит применить."
    elif delta > -3:
        verdict = f"🤷 Изменения почти не повлияли ({delta:+.1f}). Попробуйте другие параметры."
    else:
        verdict = f"⚠️ Изменения ухудшили потенциал ({delta:+.1f}). Лучше оставьте как было."

    lines = [
        "# 🎚️ What-If симуляция",
        f"**Дата:** {datetime.now().strftime('%Y-%m-%d %H:%M')}  ",
        f"**Селлер:** {user_email}",
        "",
        "## 🎯 Вердикт",
        verdict,
        "",
        "## 📊 Сравнение",
        f"| Параметр | Оригинал | Изменённый | Δ |",
        f"|---|---|---|---|",
        f"| Цена | ${original.get('price',0):.2f} | ${modified.get('price',0):.2f} | |",
        f"| Фото | {original.get('num_images',0)} | {modified.get('num_images',0)} | |",
        f"| Индекс потенциала | {hs_orig}/100 | {hs_new}/100 | {delta:+.1f} |",
        "",
        "## 🧠 Факторы после изменений",
    ]
    for f in new_result.get("top_factors", []):
        lines.append(f"- {f['feature']}: {f['value']}")

    return "\n".join(lines)


def download_report_button(report_text: str, filename_base: str, label: str = "📄 Скачать паспорт аудита"):
    """Готовая кнопка скачивания Markdown"""
    import streamlit as st
    safe_name = filename_base[:40].replace(' ', '_').replace('/', '_')
    st.download_button(
        label=label,
        data=report_text.encode('utf-8'),
        file_name=f"audit_{safe_name}_{datetime.now().strftime('%Y%m%d')}.md",
        mime="text/markdown",
    )

def generate_pricecenter_report(user_email: str, inp: dict, scan: dict,
                                mb: dict = None, verdict: str = "") -> str:
    """Паспорт Ценового центра с рыночными данными"""
    best = max(scan["results"], key=lambda r: r["health_score"])
    m_lo = min(r["price"] for r in scan["results"] if r["health_score"] >= best["health_score"] * 0.9)
    m_hi = max(r["price"] for r in scan["results"] if r["health_score"] >= best["health_score"] * 0.9)

    lines = [
        "# 💲 Отчёт ценового центра",
        f"**Дата:** {datetime.now().strftime('%Y-%m-%d %H:%M')}  ",
        f"**Селлер:** {user_email}  ",
        f"**Товар:** {inp['title']}  ",
        f"**Ваша цена:** ${inp['price']:.2f}  ",
        f"**Пик модели:** ${best['price']:.2f} (Score {best['health_score']})  ",
        f"**Коридор модели:** ${m_lo:.2f} – ${m_hi:.2f}",
        "",
        "## 🎯 Вердикт",
        verdict.replace("**", ""),
    ]

    if mb:
        lines += [
            "",
            "## 🌍 Рынок похожих товаров",
            f"- Медиана цены похожих: ${mb['median_price_all']:.2f}",
        ]
        if mb["median_price_hits"]:
            lines.append(f"- Медиана цены хитов: ${mb['median_price_hits']:.2f}")
        if mb["p25_price_hits"]:
            lines.append(f"- Коридор хитов (p25–p75): ${mb['p25_price_hits']:.2f} – ${mb['p75_price_hits']:.2f}")
        lines.append(f"- Доля хитов среди похожих: {mb['hit_rate']:.0f}%")
        lines += ["", "### Топ-5 похожих товаров"]
        for item in mb["top_similar"]:
            icon = "🏆" if item["is_hit"] else "📦"
            lines.append(f"- {icon} {item['title']} — ${item['price']:.2f}")
    else:
        lines += ["", "## 🌍 Рынок похожих товаров", "Рыночные данные не загружены."]

    lines += ["", "## Сетка цен", "| Цена | Score | Хит % | Провал % |", "|---|---|---|---|"]
    lines += [f"| ${r['price']:.2f} | {r['health_score']:.1f} | {r['hit_proba']:.1f}% | {r['flop_proba']:.1f}% |"
              for r in scan["results"]]

    return "\n".join(lines)
