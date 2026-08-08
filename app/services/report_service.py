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

from app.models.stock import ResearchReport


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
        report_type: all=全部, stock=个股, industry=行业, strategy=策略
        """
        try:
            import akshare as ak
            reports = []

            # 1. 个股研报
            if stock_code and report_type in ("all", "stock"):
                code = stock_code.split(".")[0] if "." in stock_code else stock_code
                try:
                    df = ak.stock_research_report_em(symbol=code)
                    if not df.empty:
                        for _, row in df.iterrows():
                            r = self._parse_report_row(row, stock_code, "个股")
                            if r:
                                reports.append(r)
                        logger.info(f"获取 {stock_code} 个股研报 {len(reports)} 篇")
                except Exception as e:
                    logger.warning(f"获取个股研报失败: {e}")

            # 2. 全市场研报（不限股票代码）
            if report_type in ("all", "market"):
                try:
                    df = ak.stock_research_report_em(symbol="全部")
                    if not df.empty:
                        count = 0
                        for _, row in df.iterrows():
                            r = self._parse_report_row(row, "", "全市场")
                            if r:
                                reports.append(r)
                                count += 1
                        logger.info(f"获取全市场研报 {count} 篇")
                except Exception as e:
                    logger.warning(f"获取全市场研报失败: {e}")

            # 3. 行业研报
            if report_type in ("all", "industry"):
                try:
                    # 尝试获取行业研报
                    industry_keywords = ["行业", "板块", "赛道", "领域"]
                    # 从全市场研报中筛选行业相关的
                    for r in reports[:]:
                        title = r.get("title", "")
                        if any(kw in title for kw in industry_keywords):
                            r["report_type"] = "行业"
                except Exception as e:
                    logger.warning(f"处理行业研报失败: {e}")

            # 4. 策略研报
            if report_type in ("all", "strategy"):
                try:
                    strategy_keywords = ["策略", "宏观", "市场", "A股", "大盘", "趋势", "展望", "配置"]
                    for r in reports[:]:
                        title = r.get("title", "")
                        if any(kw in title for kw in strategy_keywords):
                            if r.get("report_type", "") != "行业":
                                r["report_type"] = "策略"
                except Exception as e:
                    logger.warning(f"处理策略研报失败: {e}")

            # 去重
            seen = set()
            unique_reports = []
            for r in reports:
                h = r.get("title_hash", "")
                if h not in seen:
                    seen.add(h)
                    unique_reports.append(r)

            return unique_reports

        except ImportError:
            logger.error("akshare 未安装")
            return []
        except Exception as e:
            logger.error(f"获取研报失败: {e}")
            return []

    def _parse_report_row(self, row, stock_code: str, default_type: str) -> dict:
        """解析单条研报数据"""
        title = str(row.get("报告名称", "")).strip()
        org = str(row.get("机构", "")).strip()
        pub_date = str(row.get("日期", ""))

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

        # 获取股票代码
        code = stock_code or str(row.get("股票代码", ""))
        if code and "." not in code:
            if code.startswith("6"):
                code = f"{code}.SH"
            elif code.startswith(("0", "3")):
                code = f"{code}.SZ"
            elif code.startswith(("4", "8")):
                code = f"{code}.BJ"

        # 判断研报类型
        report_type = default_type
        title_lower = title
        if any(kw in title_lower for kw in ["行业", "板块", "赛道"]):
            report_type = "行业"
        elif any(kw in title_lower for kw in ["策略", "宏观", "市场展望", "配置"]):
            report_type = "策略"
        elif any(kw in title_lower for kw in ["公司", "个股", "深度"]):
            report_type = "个股"

        return {
            "stock_code": code,
            "title": title,
            "org_name": org,
            "analyst": str(row.get("作者", "")),
            "publish_date": dt,
            "rating": str(row.get("评级", "")),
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

        # 研报类型筛选（通过标题关键词）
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
                    ResearchReport.title.like("%配置%"),
                )
            )
        elif report_type == "stock":
            query = query.filter(
                ResearchReport.stock_code != "",
                ResearchReport.stock_code.isnot(None),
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
        """获取机构统计"""
        query = self.db.query(
            ResearchReport.org_name,
            func.count(ResearchReport.id).label("count"),
            func.max(ResearchReport.publish_date).label("latest"),
        )
        if stock_code:
            query = query.filter(ResearchReport.stock_code == stock_code)

        results = (
            query.group_by(ResearchReport.org_name)
            .order_by(desc("count"))
            .limit(20)
            .all()
        )

        return [
            {"org_name": r.org_name, "count": r.count, "latest_date": str(r.latest)}
            for r in results
        ]

    def get_rating_stats(self, stock_code: str = "") -> dict:
        """获取评级分布"""
        query = self.db.query(
            ResearchReport.rating,
            func.count(ResearchReport.id).label("count"),
        ).filter(
            ResearchReport.rating != "",
            ResearchReport.rating.isnot(None),
        )
        if stock_code:
            query = query.filter(ResearchReport.stock_code == stock_code)

        results = query.group_by(ResearchReport.rating).all()
        return {r.rating: r.count for r in results if r.rating}

    def get_daily_stats(self, days: int = 30) -> list:
        """获取每日研报数量统计"""
        start_date = date.today() - timedelta(days=days)
        results = (
            self.db.query(
                ResearchReport.publish_date,
                func.count(ResearchReport.id).label("count"),
            )
            .filter(ResearchReport.publish_date >= start_date)
            .group_by(ResearchReport.publish_date)
            .order_by(ResearchReport.publish_date)
            .all()
        )
        return [{"date": str(r.publish_date), "count": r.count} for r in results]

    def get_org_list(self) -> list:
        """获取所有机构列表"""
        results = (
            self.db.query(ResearchReport.org_name)
            .distinct()
            .order_by(ResearchReport.org_name)
            .all()
        )
        return [r.org_name for r in results if r.org_name]

    def update_ai_summary(self, report_id: int, summary: str) -> bool:
        report = self.db.query(ResearchReport).filter(ResearchReport.id == report_id).first()
        if not report:
            return False
        report.ai_summary = summary
        self.db.commit()
        return True
