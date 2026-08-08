from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional
from app.database import get_db
from app.models.user import UserWatchlist, UserNotifyConfig
from app.services.stock_service import StockService
from app.services.push_service import push_service

router = APIRouter()


class WatchlistAdd(BaseModel):
    stock_code: str
    remark: str = ""


class NotifyConfig(BaseModel):
    channel: str  # dingtalk/wecom/email
    webhook: str = ""
    enable_daily_report: bool = True
    enable_price_alert: bool = True
    enable_signal_alert: bool = False
    alert_rules: Optional[dict] = None


@router.get("/")
async def get_watchlist(user_id: int = Query(1), db: Session = Depends(get_db)):
    """获取自选股列表"""
    items = (
        db.query(UserWatchlist)
        .filter(UserWatchlist.user_id == user_id)
        .order_by(UserWatchlist.sort, UserWatchlist.created_at)
        .all()
    )

    stock_service = StockService(db)
    result = []
    for item in items:
        price = stock_service.get_latest_price(item.stock_code)
        result.append({
            "id": item.id,
            "stock_code": item.stock_code,
            "remark": item.remark or "",
            "sort": item.sort,
            "price": price.get("close") if price else None,
            "change_pct": price.get("change_pct") if price else None,
            "date": price.get("date") if price else None,
        })

    return {"data": result}


@router.post("/add")
async def add_to_watchlist(req: WatchlistAdd, user_id: int = Query(1), db: Session = Depends(get_db)):
    """添加自选股"""
    existing = db.query(UserWatchlist).filter(
        UserWatchlist.user_id == user_id,
        UserWatchlist.stock_code == req.stock_code,
    ).first()
    if existing:
        return {"msg": f"{req.stock_code} 已在自选股中", "status": "exists"}

    item = UserWatchlist(
        user_id=user_id,
        stock_code=req.stock_code,
        remark=req.remark,
    )
    db.add(item)
    db.commit()
    return {"msg": f"已添加 {req.stock_code}", "status": "ok"}


@router.delete("/remove")
async def remove_from_watchlist(stock_code: str = Query(...), user_id: int = Query(1), db: Session = Depends(get_db)):
    """移除自选股"""
    item = db.query(UserWatchlist).filter(
        UserWatchlist.user_id == user_id,
        UserWatchlist.stock_code == stock_code,
    ).first()
    if not item:
        return {"msg": f"{stock_code} 不在自选股中", "status": "not_found"}
    db.delete(item)
    db.commit()
    return {"msg": f"已移除 {stock_code}", "status": "ok"}


@router.put("/sort")
async def update_sort(stock_code: str = Query(...), sort: int = Query(0), user_id: int = Query(1), db: Session = Depends(get_db)):
    """更新排序"""
    item = db.query(UserWatchlist).filter(
        UserWatchlist.user_id == user_id,
        UserWatchlist.stock_code == stock_code,
    ).first()
    if item:
        item.sort = sort
        db.commit()
    return {"status": "ok"}


# ==========================================
# 推送配置
# ==========================================

@router.get("/notify")
async def get_notify_config(user_id: int = Query(1), db: Session = Depends(get_db)):
    """获取推送配置"""
    configs = db.query(UserNotifyConfig).filter(UserNotifyConfig.user_id == user_id).all()
    return {
        "data": [
            {
                "id": c.id,
                "channel": c.channel,
                "webhook": c.webhook or "",
                "enable_daily_report": bool(c.enable_daily_report),
                "enable_price_alert": bool(c.enable_price_alert),
                "enable_signal_alert": bool(c.enable_signal_alert),
                "alert_rules": c.alert_rules,
            }
            for c in configs
        ]
    }


@router.post("/notify")
async def save_notify_config(req: NotifyConfig, user_id: int = Query(1), db: Session = Depends(get_db)):
    """保存推送配置"""
    existing = db.query(UserNotifyConfig).filter(
        UserNotifyConfig.user_id == user_id,
        UserNotifyConfig.channel == req.channel,
    ).first()

    if existing:
        existing.webhook = req.webhook
        existing.enable_daily_report = 1 if req.enable_daily_report else 0
        existing.enable_price_alert = 1 if req.enable_price_alert else 0
        existing.enable_signal_alert = 1 if req.enable_signal_alert else 0
        existing.alert_rules = req.alert_rules
    else:
        config = UserNotifyConfig(
            user_id=user_id,
            channel=req.channel,
            webhook=req.webhook,
            enable_daily_report=1 if req.enable_daily_report else 0,
            enable_price_alert=1 if req.enable_price_alert else 0,
            enable_signal_alert=1 if req.enable_signal_alert else 0,
            alert_rules=req.alert_rules,
        )
        db.add(config)

    db.commit()
    return {"msg": "推送配置已保存", "status": "ok"}


@router.delete("/notify")
async def delete_notify_config(channel: str = Query(...), user_id: int = Query(1), db: Session = Depends(get_db)):
    """删除推送配置"""
    config = db.query(UserNotifyConfig).filter(
        UserNotifyConfig.user_id == user_id,
        UserNotifyConfig.channel == channel,
    ).first()
    if config:
        db.delete(config)
        db.commit()
    return {"status": "ok"}


@router.post("/notify/test")
async def test_push(channel: str = Query(...), user_id: int = Query(1), db: Session = Depends(get_db)):
    """测试推送"""
    config = db.query(UserNotifyConfig).filter(
        UserNotifyConfig.user_id == user_id,
        UserNotifyConfig.channel == channel,
    ).first()
    if not config or not config.webhook:
        return {"msg": "请先配置推送渠道", "status": "error"}

    success = push_service.send(
        channel=channel,
        title="🧪 StockAI 推送测试",
        content="这是一条测试消息，如果你看到了说明推送配置成功！\n\n> 数据仅供参考，不构成投资建议",
        webhook=config.webhook,
    )
    return {"msg": "推送成功" if success else "推送失败，请检查配置", "status": "ok" if success else "error"}
