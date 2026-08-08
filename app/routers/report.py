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
    report_type: str = Query("", description="研报类型: stock/industry/strategy"),
    keyword: str = Query("", description="关键词搜索"),
    days: int = Query(90, description="天数，0=全部"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """获取研报列表"""
    service = ReportService(db)
    result = service.get_reports(stock_code, org_name, rating, report_type, keyword, days, page, page_size)
    return result


@router.post("/sync")
async def sync_reports(
    stock_code: str = Query("", description="股票代码，为空则抓全市场"),
    report_type: str = Query("all", description="all/stock/industry/strategy/market"),
    db: Session = Depends(get_db),
):
    """同步研报数据"""
    service = ReportService(db)
    count = service.sync_reports(stock_code, report_type)
    return {"msg": f"同步完成，新增 {count} 篇研报", "count": count}


@router.get("/org-stats")
async def org_stats(stock_code: str = Query(""), db: Session = Depends(get_db)):
    """机构统计"""
    service = ReportService(db)
    stats = service.get_org_stats(stock_code)
    return {"data": stats}


@router.get("/rating-stats")
async def rating_stats(stock_code: str = Query(""), db: Session = Depends(get_db)):
    """评级分布"""
    service = ReportService(db)
    stats = service.get_rating_stats(stock_code)
    return {"data": stats}


@router.get("/daily-stats")
async def daily_stats(days: int = Query(30), db: Session = Depends(get_db)):
    """每日研报数量"""
    service = ReportService(db)
    stats = service.get_daily_stats(days)
    return {"data": stats}


@router.get("/orgs")
async def org_list(db: Session = Depends(get_db)):
    """机构列表"""
    service = ReportService(db)
    orgs = service.get_org_list()
    return {"data": orgs}
