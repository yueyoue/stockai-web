from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.database import get_db
from app.services.ai_service import AIService

router = APIRouter()


class ChatRequest(BaseModel):
    question: str
    user_id: int = 0


@router.post("/query")
async def chat_query(req: ChatRequest, db: Session = Depends(get_db)):
    """AI问股"""
    service = AIService(db)
    # 获取历史对话
    history = service.get_chat_history(req.user_id, limit=5) if req.user_id else []
    result = service.chat(req.question, req.user_id, history)
    return result


@router.get("/dashboard")
async def stock_dashboard(stock_code: str = Query(...), db: Session = Depends(get_db)):
    """AI个股决策仪表盘"""
    service = AIService(db)
    result = service.get_stock_dashboard(stock_code)
    return result


@router.get("/history")
async def chat_history(user_id: int = Query(0), limit: int = Query(20), db: Session = Depends(get_db)):
    """对话历史"""
    service = AIService(db)
    history = service.get_chat_history(user_id, limit)
    return {"data": history}
