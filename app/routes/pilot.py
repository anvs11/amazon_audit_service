from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.session import get_db
from database.models import PilotRequest
from auth.dependencies import get_optional_user

router = APIRouter(prefix="/pilot", tags=["pilot"])

class PilotRequestIn(BaseModel):
    email: str
    name: str
    phone: str
    company: str | None = None
    comment: str | None = None

@router.post("/request")
def request_pilot(
    data: PilotRequestIn,
    db: Session = Depends(get_db),
    current_user = Depends(get_optional_user)
):
    req = PilotRequest(
        user_id=current_user.id if current_user else None,
        email=data.email,
        name=data.name,
        phone=data.phone,
        company=data.company,
        comment=data.comment,
    )
    db.add(req)
    db.commit()
    return {"status": "ok", "id": req.id}
