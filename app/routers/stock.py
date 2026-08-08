from fastapi import APIRouter

router = APIRouter()


@router.get("/list")
async def stock_list():
    return {"msg": "股票列表接口 - 待开发", "data": []}


@router.get("/{stock_code}")
async def stock_detail(stock_code: str):
    return {
        "code": stock_code,
        "data": {
            "name": "示例股票",
            "price": 0.0,
            "change_pct": 0.0,
            "pe_ttm": 0.0,
            "pb_lf": 0.0,
            "roe": 0.0,
        },
    }


@router.get("/{stock_code}/kline")
async def stock_kline(stock_code: str, period: str = "daily", days: int = 120):
    return {"code": stock_code, "period": period, "days": days, "data": []}
