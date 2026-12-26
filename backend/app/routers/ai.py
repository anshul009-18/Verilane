from fastapi import APIRouter, Depends
from .. import services
from ..deps import chunks, get_db
from ..schemas import Query
from ..security import current_user

router = APIRouter()

@router.post("/api/ai/classify", dependencies=[Depends(current_user)])
def classify(body: Query):
    text = f"{body.subject}. {body.description}"
    return services.classify(text) | {"priority": services.urgency(text), "sentiment": services.sentiment(text)}

@router.post("/api/ai/analyze")
@router.post("/api/ai/respond")
def analyze(body: Query, db=Depends(get_db), user=Depends(current_user)):
    return services.analyze(body.subject, body.description, chunks(db, user.org_id))
