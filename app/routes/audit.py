from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from typing import List

from database.session import get_db
from database.models import User, AuditLog, Transaction
from auth.dependencies import get_current_user
from schemas.audit import AuditDay0Request, AuditWeek2Request, AuditDay0Response, AuditWeek2Response
from ml.predictor import predict_day0, predict_week2

router = APIRouter()

COST_DAY0 = 5.0
COST_WEEK2 = 10.0
COST_PRICE_SCAN = 3.0

@router.post("/audit/day0", response_model=AuditDay0Response)
async def audit_day0(
        request: Request,
        data: AuditDay0Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.balance < COST_DAY0:
        raise HTTPException(status_code=402, detail="Недостаточно средств на балансе.")

    try:
        result = predict_day0(
            app_state=request.app.state,
            title=data.title,
            description=data.description,
            price=data.price,
            store=data.store,
            num_images=data.num_images
        )

        audit_log = AuditLog(
            user_id=current_user.id,
            product_data=data.model_dump(),
            day0_result=result
        )
        db.add(audit_log)

        current_user.balance -= COST_DAY0

        tx = Transaction(
            user_id=current_user.id,
            amount=-COST_DAY0,
            type="audit_day0",
            description=f"Day-0 аудит: {data.title[:30]}"
        )
        db.add(tx)
        db.commit()

        return result

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Ошибка ML или БД: {str(e)}")


@router.post("/audit/week2", response_model=AuditWeek2Response)
async def audit_week2(
        request: Request,
        data: AuditWeek2Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.balance < COST_WEEK2:
        raise HTTPException(status_code=402, detail="Недостаточно средств на балансе.")

    try:
        week2_stats = {
            "week2_review_count": data.week2_review_count or len(data.reviews),
            "week2_avg_rating": data.week2_avg_rating or (
                sum(r.rating for r in data.reviews) / len(data.reviews) if data.reviews else 0
            )
        }

        result = predict_week2(
            app_state=request.app.state,
            day0_data=data.day0_data.model_dump(),
            product_embedding=data.product_embedding,
            reviews=[r.model_dump() for r in data.reviews],
            week2_stats=week2_stats
        )

        # обновляем последнюю запись аудита результатами Week-2
        last_audit = db.query(AuditLog).filter(AuditLog.user_id == current_user.id).order_by(
            AuditLog.created_at.desc()).first()
        if last_audit:
            last_audit.week2_result = result
            db.add(last_audit)

        current_user.balance -= COST_WEEK2

        tx = Transaction(
            user_id=current_user.id,
            amount=-COST_WEEK2,
            type="audit_week2",
            description=f"Week-2 аудит: {data.day0_data.title[:30]}"
        )
        db.add(tx)
        db.commit()

        return result

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Ошибка ML или БД: {str(e)}")


class PriceScanRequest(BaseModel):
    day0_data: AuditDay0Request
    price_range: float = 0.3
    n_points: int = 13


@router.post("/audit/price-scan")
async def price_scan(
        request: Request,
        data: PriceScanRequest,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    """Прогоняет товар по сетке цен и возвращает Health Score для каждой."""
    if current_user.balance < COST_PRICE_SCAN:
        raise HTTPException(status_code=402, detail="Недостаточно средств на балансе.")

    base_price = data.day0_data.price
    min_p = base_price * (1 - data.price_range)
    max_p = base_price * (1 + data.price_range)

    prices = [round(min_p + i * (max_p - min_p) / (data.n_points - 1), 2)
              for i in range(data.n_points)]

    try:
        results = []
        for price in prices:
            modified_data = data.day0_data.model_copy(update={"price": price})
            result = predict_day0(
                app_state=request.app.state,
                title=modified_data.title,
                description=modified_data.description,
                price=price,
                store=modified_data.store,
                num_images=modified_data.num_images
            )

            p_hit = result['probabilities']['hit']
            p_flop = result['probabilities']['flop']
            health_score = round(max(0, min(100, p_hit * 100 - p_flop * 20 + 30)), 1)

            results.append({
                "price": price,
                "health_score": health_score,
                "hit_proba": round(p_hit * 100, 1),
                "flop_proba": round(p_flop * 100, 1)
            })

        # ✅ Списание и транзакция — только после успешного расчёта
        current_user.balance -= COST_PRICE_SCAN
        db.add(Transaction(
            user_id=current_user.id,
            amount=-COST_PRICE_SCAN,
            type="price_scan",
            description=f"Ценовой центр: {data.day0_data.title[:30]}"
        ))
        db.commit()

        return {
            "base_price": base_price,
            "results": results
        }

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Ошибка ML или БД: {str(e)}")


@router.get("/audit/history")
def get_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    limit: int = 100
):
    """История аудитов пользователя."""
    audits = (
        db.query(AuditLog)
        .filter(AuditLog.user_id == current_user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": a.id,
            "created_at": a.created_at.isoformat(),
            "title": a.product_data.get("title", "Без названия"),
            "store": a.product_data.get("store", ""),
            "price": a.product_data.get("price", 0.0),
            "verdict": a.day0_result.get("verdict") if a.day0_result else None,
            "hit_proba": (a.day0_result.get("probabilities", {}).get("hit", 0)
                          if a.day0_result else 0),
            "full_product_data": a.product_data,
            "full_day0_result": a.day0_result
        } for a in audits
    ]

class MarketBenchmarkRequest(BaseModel):
    product_embedding: List[float]
    top_n: int = 50

@router.post("/audit/market-benchmark")
async def market_benchmark(request: Request, data: MarketBenchmarkRequest):
    if getattr(request.app.state, 'market_embs', None) is None:
        raise HTTPException(404, "Рыночные данные не загружены")
    sims = cosine_similarity([data.product_embedding], request.app.state.market_embs)[0]
    idx = np.argsort(sims)[-data.top_n:][::-1]
    meta = request.app.state.market_meta
    prices, targets, titles = (np.array(meta[k])[idx] for k in ('price', 'target', 'title'))
    hit_mask = targets == 2
    hit_prices = prices[hit_mask]
    return {
        "similar_count": int(len(idx)),
        "hit_rate": round(float(hit_mask.mean()) * 100, 1),
        "median_price_all": round(float(np.median(prices)), 2),
        "median_price_hits": round(float(np.median(hit_prices)), 2) if len(hit_prices) else None,
        "p25_price_hits": round(float(np.percentile(hit_prices, 25)), 2) if len(hit_prices) else None,
        "p75_price_hits": round(float(np.percentile(hit_prices, 75)), 2) if len(hit_prices) else None,
        "top_similar": [{"title": str(t)[:70], "price": round(float(p), 2), "is_hit": bool(h)}
                        for t, p, h in list(zip(titles, prices, hit_mask))[:5]],
    }

class CompareRequest(BaseModel):
    payload_a: AuditDay0Request
    payload_b: AuditDay0Request

COST_COMPARE = COST_DAY0 * 2  # 10$

@router.post("/audit/compare")
async def compare_variants(
        request: Request,
        data: CompareRequest,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    """A/B-тест: оценивает оба варианта, списает 10$, в историю пишет ТОЛЬКО победителя."""
    if current_user.balance < COST_COMPARE:
        raise HTTPException(status_code=402, detail="Недостаточно средств на балансе.")

    try:
        res_a = predict_day0(request.app.state, **data.payload_a.model_dump())
        res_b = predict_day0(request.app.state, **data.payload_b.model_dump())
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Ошибка ML: {str(e)}")

    def score(r):
        return r["probabilities"]["hit"] * 100 - r["probabilities"]["flop"] * 20 + 30

    winner = "A" if score(res_a) >= score(res_b) else "B"
    win_payload = data.payload_a if winner == "A" else data.payload_b
    win_result = res_a if winner == "A" else res_b

    # ✅ В историю — только победитель (с меткой, откуда он)
    db.add(AuditLog(
        user_id=current_user.id,
        product_data={**win_payload.model_dump(), "_source": f"A/B-тест (победитель {winner})"},
        day0_result=win_result
    ))

    # ✅ Одна транзакция на 10$
    current_user.balance -= COST_COMPARE
    db.add(Transaction(
        user_id=current_user.id,
        amount=-COST_COMPARE,
        type="compare",
        description=f"A/B-тест: {win_payload.title[:30]} (победитель {winner})"
    ))
    db.commit()

    return {"winner": winner, "result_a": res_a, "result_b": res_b}
