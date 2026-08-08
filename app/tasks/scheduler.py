"""
定时任务调度器
"""

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from loguru import logger
from app.database import SessionLocal
from app.services.stock_service import StockService


scheduler = BackgroundScheduler()


def sync_stock_list_task():
    """每日同步股票列表"""
    logger.info("[定时任务] 开始同步股票列表...")
    db = SessionLocal()
    try:
        service = StockService(db)
        count = service.sync_stock_list()
        logger.info(f"[定时任务] 股票列表同步完成，共 {count} 只")
    except Exception as e:
        logger.error(f"[定时任务] 股票列表同步失败: {e}")
    finally:
        db.close()


def sync_watchlist_kline_task():
    """盘后同步自选股K线数据"""
    logger.info("[定时任务] 开始同步自选股K线...")
    db = SessionLocal()
    try:
        from app.models.user import UserWatchlist
        watchlist = db.query(UserWatchlist.stock_code).distinct().all()
        service = StockService(db)
        total = 0
        for (stock_code,) in watchlist:
            try:
                count = service.sync_daily_kline(stock_code, days=30)
                total += count
            except Exception as e:
                logger.warning(f"同步 {stock_code} 失败: {e}")
        logger.info(f"[定时任务] 自选股K线同步完成，共 {total} 条")
    except Exception as e:
        logger.error(f"[定时任务] K线同步失败: {e}")
    finally:
        db.close()


def init_scheduler():
    """初始化定时任务"""
    # 每天 18:00 同步股票列表
    scheduler.add_job(
        sync_stock_list_task,
        CronTrigger(hour=18, minute=0),
        id="sync_stock_list",
        name="同步股票列表",
        replace_existing=True,
    )

    # 每天 16:00（盘后）同步K线
    scheduler.add_job(
        sync_watchlist_kline_task,
        CronTrigger(hour=16, minute=30),
        id="sync_watchlist_kline",
        name="同步自选股K线",
        replace_existing=True,
    )

    scheduler.start()
    logger.info("定时任务调度器已启动")


def stop_scheduler():
    """停止调度器"""
    scheduler.shutdown()
    logger.info("定时任务调度器已停止")
