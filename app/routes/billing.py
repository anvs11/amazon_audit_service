from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.session import get_db
from database.models import User, Transaction
from auth.dependencies import get_current_user

router = APIRouter(prefix="/billing", tags=["billing"])

class RechargeRequest(BaseModel):
    amount: float

@router.post("/recharge")
def recharge(
    data: RechargeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if data.amount <= 0:
        raise HTTPException(status_code=400, detail="Сумма должна быть положительной")

    current_user.balance += data.amount
    tx = Transaction(
        user_id=current_user.id,
        amount=data.amount,
        type="recharge",
        description=f"Пополнение на {data.amount}$"
    )
    db.add(tx)
    db.commit()
    db.refresh(current_user)
    return {"status": "ok", "new_balance": current_user.balance}

@router.get("/transactions")
def get_transactions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    txs = db.query(Transaction).filter(Transaction.user_id == current_user.id).order_by(Transaction.created_at.desc()).all()
    return [
        {
            "id": tx.id,
            "amount": tx.amount,
            "type": tx.type,
            "description": tx.description,
            "created_at": tx.created_at.isoformat()
        } for tx in txs
    ]
