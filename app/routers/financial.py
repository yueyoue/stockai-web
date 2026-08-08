from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.services.financial_service import FinancialService

router = APIRouter()


@router.get("/{stock_code}")
async def get_financial_data(stock_code: str, db: Session = Depends(get_db)):
    """获取财务指标摘要"""
    service = FinancialService(db)
    data = service.get_financial_summary(stock_code)
    if not data:
        return {"code": stock_code, "data": {}, "msg": "暂无数据，请先同步"}
    return {"code": stock_code, "data": data}


@router.get("/{stock_code}/rating")
async def get_valuation_rating(stock_code: str, db: Session = Depends(get_db)):
    """获取估值评级"""
    service = FinancialService(db)
    data = service.get_financial_summary(stock_code)
    rating = service.get_valuation_rating(data)
    return {"code": stock_code, "rating": rating, "data": data}


@router.post("/{stock_code}/sync")
async def sync_financial(stock_code: str, db: Session = Depends(get_db)):
    """同步财务指标"""
    service = FinancialService(db)
    count = service.sync_financial_data(stock_code)
    return {"msg": f"同步 {stock_code} 财务指标完成", "count": count}
