"""
卖方研报服务 - 采集、存储、AI摘要
"""

import hashlib
from datetime import date, datetime, timedelta
from typing import Optional
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import desc, func
from loguru import logger

from app.models.stock import ResearchReport


class ReportService:
    """研报服务"""

    def __init__(self, db: Session):
        self.db = db

    def _make_hash(self, title: str, org_name: str, publish_date: str) -> str:
        """生成研报去重哈希"""
        raw = f"{title}|{org_name}|{publish_date}"
        return hashlib.md5(raw.encode()).hexdigest()

    def fetch_reports(self, stock_code: str = "", days: int = 30) -> list:
        """从 AkShare 获取研报数据"""
        try:
            import akshare as ak

            reports = []

            # 方式1：按股票代码获取个股研报
            if stock_code:
                code = stock_code.split(".")[0] if "." in stock_code else stock_code
                try:
                    df = ak.stock_research_report_em(symbol=code)
                    if not df.empty:
                        for _, row in df.iterrows():
                            title = str(row.get("报告名称", "")).strip()
                            org = str(row.get("机构", "")).strip()
                            pub_date = str(row.get("日期", ""))
                            if not title or not org:
                                continue

                            # 解析日期
                            try:
                                if "-" in pub_date:
                                    dt = datetime.strptime(pub_date[:10], "%Y-%m-%d").date()
                                else:
                                    dt = datetime.strptime(pub_date[:8], "%Y%m%d").date()
                            except:
                                dt = date.today()

                            reports.append({
                                "stock_code": stock_code,
                                "title": title,
                                "org_name": org,
                                "analyst": str(row.get("作者", "")),
                                "publish_date": dt,
                                "rating": str(row.get("评级", "")),
                                "title_hash": self._make_hash(title, org, str(dt)),
                            })
                        logger.info(f"获取 {stock_code} 研报 {len(reports)} 篇")
                except Exception as e:
                    logger.warning(f"获取 {stock_code} 个股研报失败: {e}")

            # 方式2：获取全市场最新研报
            if not reports:
                try:
                    df = ak.stock_research_report_em(symbol="全部")
                    if not df.empty:
                        for _, row in df.head(100).iterrows():
                            title = str(row.get("报告名称", "")).strip()
                            org = str(row.get("机构", "")).strip()
                            pub_date = str(row.get("日期", ""))
                            code = str(row.get("股票代码", stock_code))
                            if not title or not org:
                                continue

                            try:
                                if "-" in pub_date:
                                    dt = datetime.strptime(pub_date[:10], "%Y-%m-%d").date()
                                else:
                                    dt = datetime.strptime(pub_date[:8], "%Y%m%d").date()
                            except:
                                dt = date.today()

                            # 标准化股票代码
                            if code and "." not in code:
                                if code.startswith("6"):
                                    code = f"{code}.SH"
                                elif code.startswith(("0", "3")):
                                    code = f"{code}.SZ"

                            reports.append({
                                "stock_code": code,
                                "title": title,
                                "org_name": org,
                                "analyst": str(row.get("作者", "")),
                                "publish_date": dt,
                                "rating": str(row.get("评级", "")),
                                "title_hash": self._make_hash(title, org, str(dt)),
                            })
                        logger.info(f"获取全市场研报 {len(reports)} 篇")
                except Exception as e:
                    logger.warning(f"获取全市场研报失败: {e}")

            return reports

        except ImportError:
            logger.error("akshare 未安装")
            return []
        except Exception as e:
            logger.error(f"获取研报失败: {e}")
            return []

    def sync_reports(self, stock_code: str = "", days: int = 30) -> int:
        """同步研报到数据库"""
        reports = self.fetch_reports(stock_code, days)
        if not reports:
            return 0

        count = 0
        for r in reports:
            # 去重检查
            existing = self.db.query(ResearchReport).filter(
                ResearchReport.title_hash == r["title_hash"]
            ).first()
            if existing:
                continue

            report = ResearchReport(
                stock_code=r["stock_code"],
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

        # 时间范围
        start_date = date.today() - timedelta(days=days)
        query = query.filter(ResearchReport.publish_date >= start_date)

        # 总数
        total = query.count()

        # 分页
        reports = query.order_by(desc(ResearchReport.publish_date)).offset(
            (page - 1) * page_size
        ).limit(page_size).all()

        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": [
                {
                    "id": r.id,
                    "stock_code": r.stock_code,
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

    def get_org_stats(self, stock_code: str) -> list:
        """获取机构评级统计"""
        results = (
            self.db.query(
                ResearchReport.org_name,
                func.count(ResearchReport.id).label("count"),
                func.max(ResearchReport.publish_date).label("latest"),
            )
            .filter(ResearchReport.stock_code == stock_code)
            .group_by(ResearchReport.org_name)
            .order_by(desc("count"))
            .limit(20)
            .all()
        )

        return [
            {
                "org_name": r.org_name,
                "count": r.count,
                "latest_date": str(r.latest),
            }
            for r in results
        ]

    def get_rating_stats(self, stock_code: str) -> dict:
        """获取评级分布统计"""
        results = (
            self.db.query(
                ResearchReport.rating,
                func.count(ResearchReport.id).label("count"),
            )
            .filter(
                ResearchReport.stock_code == stock_code,
                ResearchReport.rating != "",
                ResearchReport.rating.isnot(None),
            )
            .group_by(ResearchReport.rating)
            .all()
        )

        return {r.rating: r.count for r in results if r.rating}

    def update_ai_summary(self, report_id: int, summary: str) -> bool:
        """更新AI摘要"""
        report = self.db.query(ResearchReport).filter(ResearchReport.id == report_id).first()
        if not report:
            return False
        report.ai_summary = summary
        self.db.commit()
        return True
