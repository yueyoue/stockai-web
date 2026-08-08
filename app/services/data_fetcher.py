"""
数据采集服务 - 适配器模式
支持 AkShare（主）和 Baostock（备）
"""

from abc import ABC, abstractmethod
from datetime import date, datetime, timedelta
from typing import Optional
import pandas as pd
from loguru import logger


class DataProvider(ABC):
    """数据源基类"""

    @abstractmethod
    def get_stock_list(self) -> pd.DataFrame:
        """获取股票列表"""
        pass

    @abstractmethod
    def get_daily_kline(self, stock_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """获取日线K线数据"""
        pass

    @abstractmethod
    def get_financial_indicator(self, stock_code: str) -> pd.DataFrame:
        """获取财务指标"""
        pass


class AkShareProvider(DataProvider):
    """AkShare 数据源"""

    def __init__(self):
        try:
            import akshare as ak
            self.ak = ak
            logger.info("AkShare 数据源初始化成功")
        except ImportError:
            logger.error("akshare 未安装，请执行: pip install akshare")
            self.ak = None

    def _convert_code(self, stock_code: str) -> str:
        """转换股票代码格式: 600519.SH -> 600519"""
        return stock_code.split(".")[0] if "." in stock_code else stock_code

    def _to_standard_code(self, code: str, market: str = "") -> str:
        """转换为标准格式: 600519 -> 600519.SH"""
        if "." in code:
            return code
        code = code.strip()
        if code.startswith("6"):
            return f"{code}.SH"
        elif code.startswith(("0", "3")):
            return f"{code}.SZ"
        elif code.startswith(("4", "8")):
            return f"{code}.BJ"
        return f"{code}.SZ"

    def get_stock_list(self) -> pd.DataFrame:
        """获取全部A股列表"""
        try:
            df = self.ak.stock_info_a_code_name()
            df.columns = ["stock_code", "stock_name"]
            df["market"] = df["stock_code"].apply(
                lambda x: "SH" if x.startswith("6") else "SZ" if x.startswith(("0", "3")) else "BJ"
            )
            df["stock_code"] = df.apply(lambda r: self._to_standard_code(r["stock_code"], r["market"]), axis=1)
            logger.info(f"获取到 {len(df)} 只股票")
            return df
        except Exception as e:
            logger.error(f"获取股票列表失败: {e}")
            return pd.DataFrame()

    def get_daily_kline(self, stock_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """获取日线K线数据"""
        try:
            code = self._convert_code(stock_code)
            df = self.ak.stock_zh_a_hist(
                symbol=code,
                period="daily",
                start_date=start_date.replace("-", ""),
                end_date=end_date.replace("-", ""),
                adjust="qfq",
            )
            if df.empty:
                return pd.DataFrame()

            # 标准化列名
            df = df.rename(columns={
                "日期": "trade_date",
                "开盘": "open",
                "收盘": "close",
                "最高": "high",
                "最低": "low",
                "成交量": "volume",
                "成交额": "amount",
                "换手率": "turnover_rate",
            })
            df["stock_code"] = stock_code
            df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.date
            df = df[["stock_code", "trade_date", "open", "high", "low", "close", "volume", "amount", "turnover_rate"]]
            logger.info(f"获取 {stock_code} K线数据 {len(df)} 条")
            return df
        except Exception as e:
            logger.error(f"获取 {stock_code} K线失败: {e}")
            return pd.DataFrame()

    def get_financial_indicator(self, stock_code: str) -> pd.DataFrame:
        """获取财务指标（简化版）"""
        try:
            code = self._convert_code(stock_code)
            # 获取实时估值
            df = self.ak.stock_a_indicator_lg(symbol=code)
            if df.empty:
                return pd.DataFrame()

            df = df.rename(columns={
                "trade_date": "report_date",
                "pe": "pe_ttm",
                "pe_ttm": "pe_ttm",
                "pb": "pb_lf",
                "ps": "ps_ttm",
                "dv_ratio": "dividend_yield",
                "total_mv": "total_mv",
            })
            df["stock_code"] = stock_code
            logger.info(f"获取 {stock_code} 财务指标 {len(df)} 条")
            return df
        except Exception as e:
            logger.error(f"获取 {stock_code} 财务指标失败: {e}")
            return pd.DataFrame()


class BaostockProvider(DataProvider):
    """Baostock 备用数据源"""

    def __init__(self):
        try:
            import baostock as bs
            self.bs = bs
            self._login()
            logger.info("Baostock 数据源初始化成功")
        except ImportError:
            logger.warning("baostock 未安装，备用数据源不可用")
            self.bs = None

    def _login(self):
        if self.bs:
            self.bs.login()

    def _convert_code(self, stock_code: str) -> str:
        """转换: 600519.SH -> sh.600519"""
        if "." in stock_code:
            parts = stock_code.split(".")
            return f"{parts[1].lower()}.{parts[0]}"
        return stock_code

    def _to_standard_code(self, code: str) -> str:
        """转换: sh.600519 -> 600519.SH"""
        if "." in code:
            parts = code.split(".")
            return f"{parts[1]}.{parts[0].upper()}"
        return code

    def get_stock_list(self) -> pd.DataFrame:
        if not self.bs:
            return pd.DataFrame()
        try:
            rs = self.bs.query_stock_basic()
            data = []
            while rs.error_code == "0" and rs.next():
                row = rs.get_row_data()
                if row[4] == "1":  # 上市状态
                    data.append(row)
            df = pd.DataFrame(data, columns=rs.fields)
            df["stock_code"] = df["code"].apply(self._to_standard_code)
            df["stock_name"] = df["code_name"]
            df["market"] = df["stock_code"].apply(lambda x: x.split(".")[1] if "." in x else "")
            return df[["stock_code", "stock_name", "market"]]
        except Exception as e:
            logger.error(f"Baostock 获取股票列表失败: {e}")
            return pd.DataFrame()

    def get_daily_kline(self, stock_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        if not self.bs:
            return pd.DataFrame()
        try:
            code = self._convert_code(stock_code)
            rs = self.bs.query_history_k_data_plus(
                code, "date,open,high,low,close,volume,amount,turn",
                start_date=start_date, end_date=end_date,
                frequency="d", adjustflag="2",
            )
            data = []
            while rs.error_code == "0" and rs.next():
                data.append(rs.get_row_data())
            if not data:
                return pd.DataFrame()
            df = pd.DataFrame(data, columns=rs.fields)
            df = df.rename(columns={"date": "trade_date", "turn": "turnover_rate"})
            df["stock_code"] = stock_code
            df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.date
            for col in ["open", "high", "low", "close", "volume", "amount", "turnover_rate"]:
                df[col] = pd.to_numeric(df[col], errors="coerce")
            return df[["stock_code", "trade_date", "open", "high", "low", "close", "volume", "amount", "turnover_rate"]]
        except Exception as e:
            logger.error(f"Baostock 获取 {stock_code} K线失败: {e}")
            return pd.DataFrame()

    def get_financial_indicator(self, stock_code: str) -> pd.DataFrame:
        return pd.DataFrame()


class DataFetcher:
    """数据采集管理器 - 自动降级"""

    def __init__(self):
        self.providers = []
        try:
            self.providers.append(AkShareProvider())
        except Exception:
            pass
        try:
            self.providers.append(BaostockProvider())
        except Exception:
            pass

        if not self.providers:
            logger.warning("没有可用的数据源！")

    def _run_with_fallback(self, method: str, *args, **kwargs):
        """自动降级：主源失败切备用源"""
        for provider in self.providers:
            try:
                result = getattr(provider, method)(*args, **kwargs)
                if result is not None and not result.empty:
                    return result
            except Exception as e:
                logger.warning(f"{provider.__class__.__name__}.{method} 失败: {e}")
                continue
        logger.error(f"所有数据源的 {method} 都失败了")
        return pd.DataFrame()

    def get_stock_list(self) -> pd.DataFrame:
        return self._run_with_fallback("get_stock_list")

    def get_daily_kline(self, stock_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        return self._run_with_fallback("get_daily_kline", stock_code, start_date, end_date)

    def get_financial_indicator(self, stock_code: str) -> pd.DataFrame:
        return self._run_with_fallback("get_financial_indicator", stock_code)


# 全局单例
fetcher = DataFetcher()
