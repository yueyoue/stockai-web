"""
基本面分析服务 - 财务指标采集与分析
"""

from datetime import date, datetime
from typing import Optional
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import desc, text
from loguru import logger

from app.models.stock import StockFinancialIndicator, StockBasic


class FinancialService:
    """财务指标服务"""

    def __init__(self, db: Session):
        self.db = db

    def _fetch_financial_data(self, stock_code: str) -> dict:
        """从 AkShare 获取财务指标数据"""
        try:
            import akshare as ak

            code = stock_code.split(".")[0] if "." in stock_code else stock_code

            result = {}

            # 1. 获取个股实时估值指标
            try:
                df = ak.stock_a_indicator_lg(symbol=code)
                if not df.empty:
                    latest = df.iloc[-1]
                    result["pe_ttm"] = self._safe_float(latest.get("pe_ttm") or latest.get("pe"))
                    result["pb_lf"] = self._safe_float(latest.get("pb"))
                    result["ps_ttm"] = self._safe_float(latest.get("ps"))
                    result["total_mv"] = self._safe_float(latest.get("total_mv"))
                    # 历史PE数据用于分位计算
                    if "pe_ttm" in df.columns or "pe" in df.columns:
                        pe_col = "pe_ttm" if "pe_ttm" in df.columns else "pe"
                        pe_series = pd.to_numeric(df[pe_col], errors="coerce").dropna()
                        if len(pe_series) > 0:
                            current_pe = result.get("pe_ttm", 0)
                            if current_pe and current_pe > 0:
                                percentile = (pe_series < current_pe).sum() / len(pe_series) * 100
                                result["pe_percentile"] = round(percentile, 1)
                    logger.info(f"获取 {stock_code} 估值指标成功")
            except Exception as e:
                logger.warning(f"获取 {stock_code} 估值指标失败: {e}")

            # 2. 获取财务指标（盈利能力）
            try:
                df_fin = ak.stock_financial_analysis_indicator(symbol=code)
                if not df_fin.empty:
                    latest = df_fin.iloc[0]  # 最新一期
                    result["roe_weighted"] = self._safe_float(latest.get("净资产收益率(%)"))
                    result["gross_margin"] = self._safe_float(latest.get("销售毛利率(%)"))
                    result["net_margin"] = self._safe_float(latest.get("销售净利率(%)"))
                    result["debt_ratio"] = self._safe_float(latest.get("资产负债率(%)"))

                    # 取最近4期数据计算增速
                    if len(df_fin) >= 2:
                        prev = df_fin.iloc[1]
                        result["revenue_growth"] = self._calc_growth(
                            latest.get("主营业务收入增长率(%)"),
                            prev.get("主营业务收入增长率(%)")
                        )
                        result["profit_growth"] = self._calc_growth(
                            latest.get("净利润增长率(%)"),
                            prev.get("净利润增长率(%)")
                        )

                    # 历史ROE数据
                    roe_col = "净资产收益率(%)"
                    if roe_col in df_fin.columns:
                        roe_series = pd.to_numeric(df_fin[roe_col], errors="coerce").dropna()
                        if len(roe_series) > 0:
                            result["roe_history"] = roe_series.head(8).tolist()[::-1]

                    logger.info(f"获取 {stock_code} 财务指标成功")
            except Exception as e:
                logger.warning(f"获取 {stock_code} 财务指标失败: {e}")

            # 3. 获取利润表（营收/利润趋势）
            try:
                df_profit = ak.stock_financial_report_sina(stock=code, symbol="利润表")
                if not df_profit.empty:
                    # 提取最近8期的营收和净利润
                    revenue_col = None
                    profit_col = None
                    for col in df_profit.columns:
                        if "营业收入" in str(col) and revenue_col is None:
                            revenue_col = col
                        if "净利润" in str(col) and profit_col is None:
                            profit_col = col

                    if revenue_col and profit_col:
                        trend_data = []
                        for _, row in df_profit.head(8).iterrows():
                            trend_data.append({
                                "period": str(row.get("报表日期", "")),
                                "revenue": self._safe_float(row.get(revenue_col)),
                                "net_profit": self._safe_float(row.get(profit_col)),
                            })
                        result["profit_trend"] = trend_data[::-1]
                        logger.info(f"获取 {stock_code} 利润趋势成功")
            except Exception as e:
                logger.warning(f"获取 {stock_code} 利润表失败: {e}")

            return result

        except ImportError:
            logger.error("akshare 未安装")
            return {}
        except Exception as e:
            logger.error(f"获取 {stock_code} 财务数据失败: {e}")
            return {}

    def _safe_float(self, val) -> Optional[float]:
        """安全转换为浮点数"""
        if val is None or val == "" or val == "--":
            return None
        try:
            v = float(val)
            return round(v, 2) if not pd.isna(v) else None
        except (ValueError, TypeError):
            return None

    def _calc_growth(self, current, previous) -> Optional[float]:
        """计算增长率"""
        c = self._safe_float(current)
        p = self._safe_float(previous)
        if c is not None:
            return c
        return None

    def sync_financial_data(self, stock_code: str) -> int:
        """同步财务指标到数据库"""
        data = self._fetch_financial_data(stock_code)
        if not data:
            return 0

        # 查找或创建记录
        today = date.today()
        record = self.db.query(StockFinancialIndicator).filter(
            StockFinancialIndicator.stock_code == stock_code,
            StockFinancialIndicator.report_date == today,
        ).first()

        if not record:
            record = StockFinancialIndicator(
                stock_code=stock_code,
                report_date=today,
            )
            self.db.add(record)

        # 更新字段
        for field in ["pe_ttm", "pb_lf", "ps_ttm", "total_mv", "roe_weighted",
                       "gross_margin", "net_margin", "revenue_growth", "profit_growth",
                       "debt_ratio"]:
            if field in data and data[field] is not None:
                setattr(record, field, str(data[field]))

        self.db.commit()
        logger.info(f"同步 {stock_code} 财务指标完成")
        return 1

    def get_financial_summary(self, stock_code: str) -> dict:
        """获取财务摘要（前端展示用）"""
        # 先从数据库读取
        record = self.db.query(StockFinancialIndicator).filter(
            StockFinancialIndicator.stock_code == stock_code,
        ).order_by(desc(StockFinancialIndicator.report_date)).first()

        db_data = {}
        if record:
            db_data = {
                "pe_ttm": self._safe_float(record.pe_ttm),
                "pb_lf": self._safe_float(record.pb_lf),
                "ps_ttm": self._safe_float(record.ps_ttm),
                "total_mv": self._safe_float(record.total_mv),
                "roe_weighted": self._safe_float(record.roe_weighted),
                "gross_margin": self._safe_float(record.gross_margin),
                "net_margin": self._safe_float(record.net_margin),
                "revenue_growth": self._safe_float(record.revenue_growth),
                "profit_growth": self._safe_float(record.profit_growth),
                "debt_ratio": self._safe_float(record.debt_ratio),
                "report_date": str(record.report_date),
            }

        # 补充实时数据
        live_data = self._fetch_financial_data(stock_code)
        if live_data:
            # 实时数据覆盖数据库数据
            for key in ["pe_ttm", "pb_lf", "ps_ttm", "total_mv", "pe_percentile",
                         "roe_weighted", "gross_margin", "net_margin",
                         "revenue_growth", "profit_growth", "debt_ratio"]:
                if key in live_data and live_data[key] is not None:
                    db_data[key] = live_data[key]

            # 附加趋势数据
            if "profit_trend" in live_data:
                db_data["profit_trend"] = live_data["profit_trend"]
            if "roe_history" in live_data:
                db_data["roe_history"] = live_data["roe_history"]

        return db_data

    def get_valuation_rating(self, data: dict) -> dict:
        """估值评级"""
        rating = {"level": "unknown", "score": 0, "details": []}

        pe = data.get("pe_ttm")
        pb = data.get("pb_lf")
        roe = data.get("roe_weighted")
        debt = data.get("debt_ratio")

        score = 0
        details = []

        # PE 评级
        if pe is not None:
            if pe < 0:
                details.append({"item": "PE(TTM)", "value": pe, "status": "warning", "desc": "亏损"})
            elif pe < 15:
                score += 25
                details.append({"item": "PE(TTM)", "value": pe, "status": "good", "desc": "低估"})
            elif pe < 30:
                score += 15
                details.append({"item": "PE(TTM)", "value": pe, "status": "neutral", "desc": "合理"})
            elif pe < 60:
                score += 5
                details.append({"item": "PE(TTM)", "value": pe, "status": "warning", "desc": "偏高"})
            else:
                details.append({"item": "PE(TTM)", "value": pe, "status": "bad", "desc": "高估"})

        # PB 评级
        if pb is not None:
            if pb < 1:
                score += 20
                details.append({"item": "PB", "value": pb, "status": "good", "desc": "破净"})
            elif pb < 3:
                score += 15
                details.append({"item": "PB", "value": pb, "status": "good", "desc": "合理"})
            elif pb < 6:
                score += 8
                details.append({"item": "PB", "value": pb, "status": "neutral", "desc": "偏高"})
            else:
                details.append({"item": "PB", "value": pb, "status": "warning", "desc": "高估"})

        # ROE 评级
        if roe is not None:
            if roe > 20:
                score += 25
                details.append({"item": "ROE", "value": f"{roe}%", "status": "good", "desc": "优秀"})
            elif roe > 10:
                score += 15
                details.append({"item": "ROE", "value": f"{roe}%", "status": "neutral", "desc": "良好"})
            elif roe > 0:
                score += 5
                details.append({"item": "ROE", "value": f"{roe}%", "status": "warning", "desc": "一般"})
            else:
                details.append({"item": "ROE", "value": f"{roe}%", "status": "bad", "desc": "差"})

        # 负债率评级
        if debt is not None:
            if debt < 40:
                score += 15
                details.append({"item": "资产负债率", "value": f"{debt}%", "status": "good", "desc": "安全"})
            elif debt < 60:
                score += 8
                details.append({"item": "资产负债率", "value": f"{debt}%", "status": "neutral", "desc": "适中"})
            elif debt < 75:
                score += 3
                details.append({"item": "资产负债率", "value": f"{debt}%", "status": "warning", "desc": "偏高"})
            else:
                details.append({"item": "资产负债率", "value": f"{debt}%", "status": "bad", "desc": "高风险"})

        # 毛利率评级
        gm = data.get("gross_margin")
        if gm is not None:
            if gm > 50:
                score += 15
                details.append({"item": "毛利率", "value": f"{gm}%", "status": "good", "desc": "优秀"})
            elif gm > 30:
                score += 10
                details.append({"item": "毛利率", "value": f"{gm}%", "status": "neutral", "desc": "良好"})
            elif gm > 15:
                score += 5
                details.append({"item": "毛利率", "value": f"{gm}%", "status": "warning", "desc": "一般"})
            else:
                details.append({"item": "毛利率", "value": f"{gm}%", "status": "bad", "desc": "偏低"})

        # 综合评级
        if score >= 80:
            level = "excellent"
        elif score >= 60:
            level = "good"
        elif score >= 40:
            level = "neutral"
        elif score >= 20:
            level = "warning"
        else:
            level = "poor"

        rating["level"] = level
        rating["score"] = score
        rating["details"] = details
        return rating
