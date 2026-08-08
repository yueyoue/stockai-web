from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.services.report_service import ReportService

router = APIRouter()


@router.get("/list")
async def list_reports(
    stock_code: str = Query("", description="股票代码"),
    org_name: str = Query("", description="券商机构"),
    rating: str = Query("", description="评级"),
    days: int = Query(90, description="天数"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """获取研报列表"""
    service = ReportService(db)
    result = service.get_reports(stock_code, org_name, rating, days, page, page_size)
    return result


@router.post("/sync")
async def sync_reports(
    stock_code: str = Query("", description="股票代码，为空则抓全市场"),
    days: int = Query(30),
    db: Session = Depends(get_db),
):
    """同步研报数据"""
    service = ReportService(db)
    count = service.sync_reports(stock_code, days)
    return {"msg": f"同步完成，新增 {count} 篇研报", "count": count}


@router.get("/org-stats")
async def org_stats(stock_code: str = Query(...), db: Session = Depends(get_db)):
    """机构评级统计"""
    service = ReportService(db)
    stats = service.get_org_stats(stock_code)
    return {"code": stock_code, "data": stats}


@router.get("/rating-stats")
async def rating_stats(stock_code: str = Query(...), db: Session = Depends(get_db)):
    """评级分布统计"""
    service = ReportService(db)
    stats = service.get_rating_stats(stock_code)
    return {"code": stock_code, "data": stats}
