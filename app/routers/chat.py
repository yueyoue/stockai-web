from fastapi import APIRouter

router = APIRouter()


@router.post("/query")
async def chat_query(question: str):
    return {
        "question": question,
        "answer": "AI分析功能开发中，敬请期待...",
    }


@router.get("/history")
async def chat_history():
    return {"msg": "对话历史 - 待开发", "data": []}
