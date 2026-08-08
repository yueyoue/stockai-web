from sqlalchemy import Column, String, Date, DateTime, BigInteger, Integer, JSON, Text, SmallInteger
from sqlalchemy.sql import func
from app.database import Base


class StockBasic(Base):
    """股票基础信息"""
    __tablename__ = "stock_basic"

    stock_code = Column(String(10), primary_key=True)
    stock_name = Column(String(50), nullable=False)
    market = Column(String(5), nullable=False, comment="SH/SZ/BJ")
    industry = Column(String(64))
    concept = Column(JSON)
    list_date = Column(Date)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class StockDailyKline(Base):
    """日线K线数据"""
    __tablename__ = "stock_daily_kline"

    stock_code = Column(String(10), primary_key=True)
    trade_date = Column(Date, primary_key=True)
    open = Column(String(10), nullable=False)
    high = Column(String(10), nullable=False)
    low = Column(String(10), nullable=False)
    close = Column(String(10), nullable=False)
    volume = Column(BigInteger, nullable=False)
    amount = Column(String(18), nullable=False)
    turnover_rate = Column(String(5))


class StockFinancialIndicator(Base):
    """财务指标"""
    __tablename__ = "stock_financial_indicator"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), nullable=False)
    report_date = Column(Date, nullable=False)
    pe_ttm = Column(String(10))
    pb_lf = Column(String(10))
    ps_ttm = Column(String(10))
    peg = Column(String(5))
    total_mv = Column(String(18))
    roe_weighted = Column(String(5))
    gross_margin = Column(String(5))
    net_margin = Column(String(5))
    revenue_growth = Column(String(8))
    profit_growth = Column(String(8))
    debt_ratio = Column(String(5))
    goodwill_ratio = Column(String(5))


class StockAnalysisCache(Base):
    """AI分析缓存"""
    __tablename__ = "stock_analysis_cache"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), nullable=False)
    cache_date = Column(Date, nullable=False)
    tech_score = Column(SmallInteger)
    fund_score = Column(SmallInteger)
    support_price = Column(String(10))
    pressure_price = Column(String(10))
    ai_report = Column(Text)
    risk_list = Column(JSON)
    highlight_list = Column(JSON)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ResearchReport(Base):
    """卖方研报"""
    __tablename__ = "research_reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), nullable=False)
    title = Column(String(255), nullable=False)
    org_name = Column(String(64), nullable=False)
    analyst = Column(String(64))
    publish_date = Column(Date, nullable=False)
    rating = Column(String(20))
    target_price = Column(String(10))
    source_pdf_url = Column(String(512))
    ai_summary = Column(Text)
    core_view = Column(JSON)
    profit_forecast = Column(JSON)
    title_hash = Column(String(32))
    created_at = Column(DateTime, server_default=func.now())


class StockNews(Base):
    """新闻舆情"""
    __tablename__ = "stock_news"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), nullable=False)
    title = Column(String(255), nullable=False)
    content = Column(Text)
    news_time = Column(DateTime, nullable=False)
    source = Column(String(32))
    sentiment = Column(SmallInteger, default=0)
    created_at = Column(DateTime, server_default=func.now())
