"""
消息推送服务 - 钉钉/企微/Email 适配器
"""

import json
import smtplib
from abc import ABC, abstractmethod
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
import requests
from loguru import logger


class PushProvider(ABC):
    """推送渠道基类"""

    @abstractmethod
    def send(self, title: str, content: str, **kwargs) -> bool:
        pass


class DingTalkProvider(PushProvider):
    """钉钉 Webhook 推送"""

    def send(self, title: str, content: str, webhook: str = "", **kwargs) -> bool:
        if not webhook:
            logger.warning("钉钉 Webhook 未配置")
            return False
        try:
            data = {
                "msgtype": "markdown",
                "markdown": {"title": title, "text": content},
            }
            resp = requests.post(webhook, json=data, timeout=10)
            result = resp.json()
            if result.get("errcode") == 0:
                logger.info(f"钉钉推送成功: {title}")
                return True
            else:
                logger.error(f"钉钉推送失败: {result}")
                return False
        except Exception as e:
            logger.error(f"钉钉推送异常: {e}")
            return False


class WeComProvider(PushProvider):
    """企业微信 Webhook 推送"""

    def send(self, title: str, content: str, webhook: str = "", **kwargs) -> bool:
        if not webhook:
            logger.warning("企微 Webhook 未配置")
            return False
        try:
            data = {
                "msgtype": "markdown",
                "markdown": {"content": f"### {title}\n{content}"},
            }
            resp = requests.post(webhook, json=data, timeout=10)
            result = resp.json()
            if result.get("errcode") == 0:
                logger.info(f"企微推送成功: {title}")
                return True
            else:
                logger.error(f"企微推送失败: {result}")
                return False
        except Exception as e:
            logger.error(f"企微推送异常: {e}")
            return False


class EmailProvider(PushProvider):
    """Email SMTP 推送"""

    def send(
        self,
        title: str,
        content: str,
        smtp_host: str = "",
        smtp_port: int = 465,
        smtp_user: str = "",
        smtp_password: str = "",
        to_email: str = "",
        **kwargs,
    ) -> bool:
        if not all([smtp_host, smtp_user, smtp_password, to_email]):
            logger.warning("邮件配置不完整")
            return False
        try:
            msg = MIMEMultipart()
            msg["From"] = smtp_user
            msg["To"] = to_email
            msg["Subject"] = title
            msg.attach(MIMEText(content, "html", "utf-8"))

            with smtplib.SMTP_SSL(smtp_host, smtp_port) as server:
                server.login(smtp_user, smtp_password)
                server.sendmail(smtp_user, to_email, msg.as_string())

            logger.info(f"邮件推送成功: {title} -> {to_email}")
            return True
        except Exception as e:
            logger.error(f"邮件推送异常: {e}")
            return False


class PushService:
    """推送管理器"""

    def __init__(self):
        self.providers = {
            "dingtalk": DingTalkProvider(),
            "wecom": WeComProvider(),
            "email": EmailProvider(),
        }

    def send(self, channel: str, title: str, content: str, **kwargs) -> bool:
        """发送推送"""
        provider = self.providers.get(channel)
        if not provider:
            logger.error(f"不支持的推送渠道: {channel}")
            return False
        return provider.send(title, content, **kwargs)

    def send_daily_report(self, channel: str, webhook: str, reports: list, **kwargs) -> bool:
        """发送每日复盘报告"""
        title = f"📈 StockAI 每日复盘 - {kwargs.get('date', '')}"

        lines = []
        for r in reports:
            code = r.get("code", "")
            name = r.get("name", code)
            price = r.get("price", 0)
            change = r.get("change_pct", 0)
            arrow = "🔴" if change >= 0 else "🟢"
            lines.append(f"- {arrow} **{name}**({code}) {price}元 {'+' if change >= 0 else ''}{change}%")

        content = "\n".join(lines) if lines else "今日无自选股数据"
        content += "\n\n> 数据仅供参考，不构成投资建议"

        return self.send(channel, title, content, webhook=webhook, **kwargs)

    def send_price_alert(self, channel: str, webhook: str, stock_code: str, stock_name: str, price: float, alert_type: str, alert_price: float) -> bool:
        """发送价格预警"""
        emoji = "🚨" if alert_type == "above" else "⚠️"
        direction = "突破" if alert_type == "above" else "跌破"
        title = f"{emoji} 价格预警: {stock_name}"
        content = f"**{stock_name}**({stock_code}) 当前价 {price}元，{direction}预警价 {alert_price}元\n\n> 数据仅供参考，不构成投资建议"

        return self.send(channel, title, content, webhook=webhook)


# 全局单例
push_service = PushService()
