from sqlalchemy import Column, String, Integer, SmallInteger, DateTime, JSON, BigInteger, Text
from sqlalchemy.sql import func
from app.database import Base


class User(Base):
    """用户表"""
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), nullable=False, unique=True)
    password_hash = Column(String(255), nullable=False)
    email = Column(String(100))
    user_level = Column(SmallInteger, default=1, comment="1免费 2付费")
    status = Column(SmallInteger, default=1, comment="1正常 0禁用")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class UserWatchlist(Base):
    """用户自选股"""
    __tablename__ = "user_watchlist"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False)
    stock_code = Column(String(10), nullable=False)
    remark = Column(String(100))
    sort = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class UserNotifyConfig(Base):
    """用户推送配置"""
    __tablename__ = "user_notify_config"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False)
    channel = Column(String(20), nullable=False)
    webhook = Column(String(500))
    enable_daily_report = Column(SmallInteger, default=1)
    enable_price_alert = Column(SmallInteger, default=1)
    enable_signal_alert = Column(SmallInteger, default=0)
    alert_rules = Column(JSON)
    created_at = Column(DateTime, server_default=func.now())


class UserChatHistory(Base):
    """用户对话历史"""
    __tablename__ = "user_chat_history"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False)
    stock_code = Column(String(10))
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
