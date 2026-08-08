from fastapi import APIRouter

router = APIRouter()


@router.get("/")
async def get_watchlist():
    return {"msg": "自选股列表 - 待开发", "data": []}


@router.post("/add")
async def add_to_watchlist(stock_code: str):
    return {"msg": f"已添加 {stock_code} 到自选股", "status": "ok"}


@router.delete("/remove")
async def remove_from_watchlist(stock_code: str):
    return {"msg": f"已从自选股移除 {stock_code}", "status": "ok"}
