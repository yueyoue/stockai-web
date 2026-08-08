from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.services.stock_service import StockService

router = APIRouter()


@router.get("/search")
async def search_stocks(q: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    """搜索股票"""
    service = StockService(db)
    results = service.search_stocks(q)
    return {"data": results}


@router.get("/list")
async def stock_list(db: Session = Depends(get_db)):
    """股票列表"""
    service = StockService(db)
    stocks = service.get_all_stocks()
    return {"total": len(stocks), "data": stocks}


@router.post("/sync")
async def sync_stock_list(db: Session = Depends(get_db)):
    """同步股票列表"""
    service = StockService(db)
    count = service.sync_stock_list()
    return {"msg": f"同步完成，共 {count} 只股票", "count": count}


@router.get("/{stock_code}")
async def stock_detail(stock_code: str, db: Session = Depends(get_db)):
    """个股详情"""
    service = StockService(db)
    price = service.get_latest_price(stock_code)
    if not price:
        return {"error": f"未找到 {stock_code} 的数据"}
    return {"data": price}


@router.get("/{stock_code}/kline")
async def stock_kline(stock_code: str, days: int = 120, db: Session = Depends(get_db)):
    """K线数据"""
    service = StockService(db)
    klines = service.get_kline_data(stock_code, days)
    return {"code": stock_code, "days": days, "count": len(klines), "data": klines}


@router.post("/{stock_code}/sync")
async def sync_kline(stock_code: str, days: int = 365, db: Session = Depends(get_db)):
    """同步K线数据"""
    service = StockService(db)
    count = service.sync_daily_kline(stock_code, days)
    return {"msg": f"同步 {stock_code} 完成，新增 {count} 条", "count": count}


@router.get("/{stock_code}/indicators")
async def stock_indicators(stock_code: str, db: Session = Depends(get_db)):
    """技术指标"""
    service = StockService(db)
    return {
        "code": stock_code,
        "ma": service.calc_ma(stock_code),
        "macd": service.calc_macd(stock_code),
        "kdj": service.calc_kdj(stock_code),
        "rsi": service.calc_rsi(stock_code),
        "boll": service.calc_boll(stock_code),
    }
