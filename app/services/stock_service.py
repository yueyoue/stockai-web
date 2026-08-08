"""
股票数据服务 - 数据库读写
"""

from datetime import date, timedelta
from typing import Optional
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import text, desc
from loguru import logger

from app.models.stock import StockBasic, StockDailyKline, StockFinancialIndicator
from app.services.data_fetcher import fetcher


class StockService:
    """股票数据服务"""

    def __init__(self, db: Session):
        self.db = db

    # ==========================================
    # 股票列表
    # ==========================================

    def sync_stock_list(self) -> int:
        """同步股票列表到数据库"""
        df = fetcher.get_stock_list()
        if df.empty:
            return 0

        count = 0
        for _, row in df.iterrows():
            existing = self.db.query(StockBasic).filter(
                StockBasic.stock_code == row["stock_code"]
            ).first()

            if existing:
                existing.stock_name = row["stock_name"]
                existing.market = row["market"]
            else:
                stock = StockBasic(
                    stock_code=row["stock_code"],
                    stock_name=row["stock_name"],
                    market=row["market"],
                )
                self.db.add(stock)
            count += 1

        self.db.commit()
        logger.info(f"同步股票列表完成，共 {count} 只")
        return count

    def search_stocks(self, keyword: str, limit: int = 20) -> list:
        """搜索股票（代码或名称）"""
        stocks = self.db.query(StockBasic).filter(
            (StockBasic.stock_code.like(f"%{keyword}%")) |
            (StockBasic.stock_name.like(f"%{keyword}%"))
        ).limit(limit).all()
        return [
            {"code": s.stock_code, "name": s.stock_name, "market": s.market}
            for s in stocks
        ]

    def get_all_stocks(self) -> list:
        """获取全部股票"""
        stocks = self.db.query(StockBasic).order_by(StockBasic.stock_code).all()
        return [
            {"code": s.stock_code, "name": s.stock_name, "market": s.market, "industry": s.industry}
            for s in stocks
        ]

    # ==========================================
    # K线数据
    # ==========================================

    def sync_daily_kline(self, stock_code: str, days: int = 365) -> int:
        """同步指定股票的日线数据"""
        end_date = date.today()
        start_date = end_date - timedelta(days=days)

        # 检查已有数据，增量更新
        latest = self.db.query(StockDailyKline).filter(
            StockDailyKline.stock_code == stock_code
        ).order_by(desc(StockDailyKline.trade_date)).first()

        if latest:
            start_date = latest.trade_date + timedelta(days=1)
            if start_date > end_date:
                logger.info(f"{stock_code} 数据已是最新")
                return 0

        df = fetcher.get_daily_kline(stock_code, str(start_date), str(end_date))
        if df.empty:
            return 0

        count = 0
        for _, row in df.iterrows():
            existing = self.db.query(StockDailyKline).filter(
                StockDailyKline.stock_code == row["stock_code"],
                StockDailyKline.trade_date == row["trade_date"],
            ).first()

            if not existing:
                kline = StockDailyKline(
                    stock_code=row["stock_code"],
                    trade_date=row["trade_date"],
                    open=str(row["open"]),
                    high=str(row["high"]),
                    low=str(row["low"]),
                    close=str(row["close"]),
                    volume=int(row["volume"]),
                    amount=str(row["amount"]),
                    turnover_rate=str(row.get("turnover_rate", 0)),
                )
                self.db.add(kline)
                count += 1

        self.db.commit()
        logger.info(f"同步 {stock_code} K线数据 {count} 条")
        return count

    def get_kline_data(self, stock_code: str, days: int = 120) -> list:
        """获取K线数据（前端展示用）"""
        start_date = date.today() - timedelta(days=days)
        klines = self.db.query(StockDailyKline).filter(
            StockDailyKline.stock_code == stock_code,
            StockDailyKline.trade_date >= start_date,
        ).order_by(StockDailyKline.trade_date).all()

        return [
            {
                "date": str(k.trade_date),
                "open": float(k.open),
                "close": float(k.close),
                "high": float(k.high),
                "low": float(k.low),
                "volume": int(k.volume),
                "amount": float(k.amount),
                "turnover_rate": float(k.turnover_rate) if k.turnover_rate else 0,
            }
            for k in klines
        ]

    def get_latest_price(self, stock_code: str) -> Optional[dict]:
        """获取最新价格"""
        kline = self.db.query(StockDailyKline).filter(
            StockDailyKline.stock_code == stock_code,
        ).order_by(desc(StockDailyKline.trade_date)).first()

        if not kline:
            return None

        # 计算涨跌幅
        prev = self.db.query(StockDailyKline).filter(
            StockDailyKline.stock_code == stock_code,
            StockDailyKline.trade_date < kline.trade_date,
        ).order_by(desc(StockDailyKline.trade_date)).first()

        close = float(kline.close)
        prev_close = float(prev.close) if prev else close
        change_pct = round((close - prev_close) / prev_close * 100, 2) if prev_close else 0

        return {
            "code": stock_code,
            "date": str(kline.trade_date),
            "close": close,
            "open": float(kline.open),
            "high": float(kline.high),
            "low": float(kline.low),
            "volume": int(kline.volume),
            "amount": float(kline.amount),
            "change_pct": change_pct,
        }

    # ==========================================
    # 技术指标计算
    # ==========================================

    def calc_ma(self, stock_code: str, days: int = 250) -> dict:
        """计算均线指标"""
        klines = self.get_kline_data(stock_code, days)
        if len(klines) < 5:
            return {}

        closes = [k["close"] for k in klines]
        dates = [k["date"] for k in klines]

        def ma(data, period):
            result = []
            for i in range(len(data)):
                if i < period - 1:
                    result.append(None)
                else:
                    result.append(round(sum(data[i - period + 1:i + 1]) / period, 2))
            return result

        return {
            "dates": dates,
            "closes": closes,
            "volumes": [k["volume"] for k in klines],
            "klines": klines,
            "ma5": ma(closes, 5),
            "ma10": ma(closes, 10),
            "ma20": ma(closes, 20),
            "ma60": ma(closes, 60),
        }

    def calc_macd(self, stock_code: str, days: int = 250) -> dict:
        """计算 MACD"""
        klines = self.get_kline_data(stock_code, days)
        if len(klines) < 26:
            return {}

        closes = [k["close"] for k in klines]
        dates = [k["date"] for k in klines]

        # EMA 计算
        def ema(data, period):
            result = [data[0]]
            multiplier = 2 / (period + 1)
            for i in range(1, len(data)):
                result.append(round(data[i] * multiplier + result[-1] * (1 - multiplier), 4))
            return result

        ema12 = ema(closes, 12)
        ema26 = ema(closes, 26)
        dif = [round(a - b, 4) for a, b in zip(ema12, ema26)]
        dea = ema(dif, 9)
        macd = [round((d - e) * 2, 4) for d, e in zip(dif, dea)]

        return {
            "dates": dates,
            "dif": dif,
            "dea": dea,
            "macd": macd,
        }

    def calc_kdj(self, stock_code: str, days: int = 120) -> dict:
        """计算 KDJ"""
        klines = self.get_kline_data(stock_code, days)
        if len(klines) < 9:
            return {}

        dates = [k["date"] for k in klines]
        highs = [k["high"] for k in klines]
        lows = [k["low"] for k in klines]
        closes = [k["close"] for k in klines]

        k_values, d_values, j_values = [], [], []
        k, d = 50, 50

        for i in range(len(closes)):
            if i < 8:
                k_values.append(50)
                d_values.append(50)
                j_values.append(50)
                continue
            high_9 = max(highs[i - 8:i + 1])
            low_9 = min(lows[i - 8:i + 1])
            if high_9 == low_9:
                rsv = 50
            else:
                rsv = (closes[i] - low_9) / (high_9 - low_9) * 100
            k = round(2 / 3 * k + 1 / 3 * rsv, 2)
            d = round(2 / 3 * d + 1 / 3 * k, 2)
            j = round(3 * k - 2 * d, 2)
            k_values.append(k)
            d_values.append(d)
            j_values.append(j)

        return {"dates": dates, "k": k_values, "d": d_values, "j": j_values}

    def calc_rsi(self, stock_code: str, days: int = 120) -> dict:
        """计算 RSI"""
        klines = self.get_kline_data(stock_code, days)
        if len(klines) < 15:
            return {}

        closes = [k["close"] for k in klines]
        dates = [k["date"] for k in klines]

        def rsi(data, period):
            result = [None] * period
            for i in range(period, len(data)):
                gains, losses = [], []
                for j in range(i - period + 1, i + 1):
                    change = data[j] - data[j - 1]
                    if change > 0:
                        gains.append(change)
                    else:
                        losses.append(abs(change))
                avg_gain = sum(gains) / period if gains else 0
                avg_loss = sum(losses) / period if losses else 0.001
                rs = avg_gain / avg_loss
                result.append(round(100 - 100 / (1 + rs), 2))
            return result

        return {
            "dates": dates,
            "rsi6": rsi(closes, 6),
            "rsi12": rsi(closes, 12),
            "rsi24": rsi(closes, 24),
        }

    def calc_boll(self, stock_code: str, days: int = 120) -> dict:
        """计算布林带"""
        klines = self.get_kline_data(stock_code, days)
        if len(klines) < 20:
            return {}

        closes = [k["close"] for k in klines]
        dates = [k["date"] for k in klines]

        upper, mid, lower = [], [], []
        for i in range(len(closes)):
            if i < 19:
                upper.append(None)
                mid.append(None)
                lower.append(None)
                continue
            period_data = closes[i - 19:i + 1]
            m = sum(period_data) / 20
            std = (sum((x - m) ** 2 for x in period_data) / 20) ** 0.5
            mid.append(round(m, 2))
            upper.append(round(m + 2 * std, 2))
            lower.append(round(m - 2 * std, 2))

        return {"dates": dates, "upper": upper, "mid": mid, "lower": lower}
