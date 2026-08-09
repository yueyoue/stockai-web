"""
卖方研报服务 - 全市场研报聚合
"""

import hashlib
from datetime import date, datetime, timedelta
from typing import Optional
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import desc, func, or_
from loguru import logger

from app.models.stock import ResearchReport, StockBasic


class ReportService:
    """研报服务"""

    def __init__(self, db: Session):
        self.db = db

    def _make_hash(self, title: str, org_name: str, publish_date: str) -> str:
        raw = f"{title}|{org_name}|{publish_date}"
        return hashlib.md5(raw.encode()).hexdigest()

    def fetch_reports(self, stock_code: str = "", report_type: str = "all") -> list:
        """
        从 AkShare 获取研报数据
        stock_code: 指定股票代码，为空则抓取热门股票
        report_type: all/stock/industry/strategy
        """
        try:
            import akshare as ak
            reports = []

            # 确定要抓取的股票列表
            target_codes = []
            if stock_code:
                target_codes = [stock_code]
            else:
                # 全市场研报：抓取热门股票的研报
                # 从数据库取市值较大的股票
                popular_stocks = self.db.query(StockBasic.stock_code).filter(
                    StockBasic.stock_code.in_([
                        "600519.SH", "000858.SZ", "300750.SZ", "601318.SH", "000001.SZ",
                        "600036.SH", "601398.SH", "601288.SH", "600276.SH", "000333.SZ",
                        "600900.SH", "601012.SH", "600030.SH", "300059.SZ", "002714.SZ",
                        "601899.SH", "600809.SH", "000568.SZ", "002304.SZ", "601166.SH",
                        "000725.SZ", "600000.SH", "601668.SH", "600585.SH", "002352.SZ",
                        "300760.SZ", "688981.SH", "601888.SH", "300015.SZ", "600031.SH",
                    ])
                ).all()
                target_codes = [s[0] for s in popular_stocks]

            # 逐个抓取
            for code in target_codes[:20]:  # 最多抓20只，避免太慢
                try:
                    raw_code = code.split(".")[0] if "." in code else code
                    df = ak.stock_research_report_em(symbol=raw_code)
                    if df.empty:
                        continue

                    for _, row in df.iterrows():
                        r = self._parse_report_row(row, code, report_type)
                        if r:
                            reports.append(r)
                except Exception as e:
                    logger.warning(f"获取 {code} 研报失败: {e}")
                    continue

            # 去重
            seen = set()
            unique_reports = []
            for r in reports:
                h = r.get("title_hash", "")
                if h not in seen:
                    seen.add(h)
                    unique_reports.append(r)

            logger.info(f"共获取 {len(unique_reports)} 篇研报")
            return unique_reports

        except ImportError:
            logger.error("akshare 未安装")
            return []
        except Exception as e:
            logger.error(f"获取研报失败: {e}")
            return []

    def _parse_report_row(self, row, stock_code: str, default_type: str) -> dict:
        """解析单条研报数据 - 适配 AkShare 实际列名"""
        # AkShare 实际列名: 报告名称, 东财评级, 机构, 日期, 报告PDF链接, 股票代码, 股票简称, 行业
        title = str(row.get("报告名称", "")).strip()
        org = str(row.get("机构", "")).strip()
        pub_date = str(row.get("日期", ""))
        rating = str(row.get("东财评级", "")).strip()  # 注意：是"东财评级"不是"评级"
        pdf_url = str(row.get("报告PDF链接", "")).strip()
        industry = str(row.get("行业", "")).strip()

        if not title or not org:
            return None

        # 解析日期
        try:
            if "-" in pub_date:
                dt = datetime.strptime(pub_date[:10], "%Y-%m-%d").date()
            else:
                dt = datetime.strptime(pub_date[:8], "%Y%m%d").date()
        except:
            dt = date.today()

        # 股票代码
        code = stock_code
        if not code:
            raw_code = str(row.get("股票代码", ""))
            if raw_code:
                if raw_code.startswith("6"):
                    code = f"{raw_code}.SH"
                elif raw_code.startswith(("0", "3")):
                    code = f"{raw_code}.SZ"

        # 判断研报类型
        report_type = default_type
        if any(kw in title for kw in ["行业", "板块", "赛道", "领域"]):
            report_type = "行业"
        elif any(kw in title for kw in ["策略", "宏观", "市场展望", "配置"]):
            report_type = "策略"

        return {
            "stock_code": code,
            "title": title,
            "org_name": org,
            "analyst": "",  # AkShare 接口没有作者字段
            "publish_date": dt,
            "rating": rating,
            "target_price": None,
            "pdf_url": pdf_url if pdf_url and pdf_url != "nan" else "",
            "industry": industry,
            "report_type": report_type,
            "title_hash": self._make_hash(title, org, str(dt)),
        }

    def sync_reports(self, stock_code: str = "", report_type: str = "all") -> int:
        """同步研报到数据库"""
        reports = self.fetch_reports(stock_code, report_type)
        if not reports:
            return 0

        count = 0
        for r in reports:
            existing = self.db.query(ResearchReport).filter(
                ResearchReport.title_hash == r["title_hash"]
            ).first()
            if existing:
                continue

            report = ResearchReport(
                stock_code=r.get("stock_code", ""),
                title=r["title"],
                org_name=r["org_name"],
                analyst=r.get("analyst", ""),
                publish_date=r["publish_date"],
                rating=r.get("rating", ""),
                source_pdf_url=r.get("pdf_url", ""),
                title_hash=r["title_hash"],
            )
            self.db.add(report)
            count += 1

        self.db.commit()
        logger.info(f"新增研报 {count} 篇")
        return count

    def get_reports(
        self,
        stock_code: str = "",
        org_name: str = "",
        rating: str = "",
        report_type: str = "",
        keyword: str = "",
        days: int = 90,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        """获取研报列表（分页 + 筛选）"""
        query = self.db.query(ResearchReport)

        if stock_code:
            query = query.filter(ResearchReport.stock_code == stock_code)
        if org_name:
            query = query.filter(ResearchReport.org_name.like(f"%{org_name}%"))
        if rating:
            query = query.filter(ResearchReport.rating.like(f"%{rating}%"))
        if keyword:
            query = query.filter(
                or_(
                    ResearchReport.title.like(f"%{keyword}%"),
                    ResearchReport.org_name.like(f"%{keyword}%"),
                    ResearchReport.analyst.like(f"%{keyword}%"),
                )
            )

        # 时间范围
        if days > 0:
            start_date = date.today() - timedelta(days=days)
            query = query.filter(ResearchReport.publish_date >= start_date)

        # 研报类型筛选
        if report_type == "industry":
            query = query.filter(
                or_(
                    ResearchReport.title.like("%行业%"),
                    ResearchReport.title.like("%板块%"),
                    ResearchReport.title.like("%赛道%"),
                )
            )
        elif report_type == "strategy":
            query = query.filter(
                or_(
                    ResearchReport.title.like("%策略%"),
                    ResearchReport.title.like("%宏观%"),
                    ResearchReport.title.like("%展望%"),
                )
            )

        total = query.count()

        reports = query.order_by(desc(ResearchReport.publish_date)).offset(
            (page - 1) * page_size
        ).limit(page_size).all()

        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": (total + page_size - 1) // page_size,
            "data": [
                {
                    "id": r.id,
                    "stock_code": r.stock_code or "",
                    "title": r.title,
                    "org_name": r.org_name,
                    "analyst": r.analyst or "",
                    "publish_date": str(r.publish_date),
                    "rating": r.rating or "",
                    "target_price": float(r.target_price) if r.target_price else None,
                    "ai_summary": r.ai_summary or "",
                    "source_url": r.source_pdf_url or "",
                }
                for r in reports
            ],
        }

    def get_org_stats(self, stock_code: str = "") -> list:
        query = self.db.query(
            ResearchReport.org_name,
            func.count(ResearchReport.id).label("count"),
            func.max(ResearchReport.publish_date).label("latest"),
        )
        if stock_code:
            query = query.filter(ResearchReport.stock_code == stock_code)
        results = query.group_by(ResearchReport.org_name).order_by(desc("count")).limit(20).all()
        return [{"org_name": r.org_name, "count": r.count, "latest_date": str(r.latest)} for r in results]

    def get_rating_stats(self, stock_code: str = "") -> dict:
        query = self.db.query(
            ResearchReport.rating,
            func.count(ResearchReport.id).label("count"),
        ).filter(ResearchReport.rating != "", ResearchReport.rating.isnot(None))
        if stock_code:
            query = query.filter(ResearchReport.stock_code == stock_code)
        results = query.group_by(ResearchReport.rating).all()
        return {r.rating: r.count for r in results if r.rating}

    def get_daily_stats(self, days: int = 30) -> list:
        start_date = date.today() - timedelta(days=days)
        results = (
            self.db.query(ResearchReport.publish_date, func.count(ResearchReport.id).label("count"))
            .filter(ResearchReport.publish_date >= start_date)
            .group_by(ResearchReport.publish_date)
            .order_by(ResearchReport.publish_date)
            .all()
        )
        return [{"date": str(r.publish_date), "count": r.count} for r in results]

    def get_org_list(self) -> list:
        results = self.db.query(ResearchReport.org_name).distinct().order_by(ResearchReport.org_name).all()
        return [r.org_name for r in results if r.org_name]

    def update_ai_summary(self, report_id: int, summary: str) -> bool:
        report = self.db.query(ResearchReport).filter(ResearchReport.id == report_id).first()
        if not report:
            return False
        report.ai_summary = summary
        self.db.commit()
        return True
