"""
AI问股服务 - LLM对接 + 数据组装
"""

import json
import re
from datetime import date
from typing import Optional
from sqlalchemy.orm import Session
from loguru import logger

from app.config import settings
from app.services.stock_service import StockService
from app.services.financial_service import FinancialService
from app.services.report_service import ReportService


class AIService:
    """AI智能问股服务"""

    def __init__(self, db: Session):
        self.db = db
        self.stock_service = StockService(db)
        self.financial_service = FinancialService(db)
        self.report_service = ReportService(db)

    def _extract_stock_code(self, question: str) -> Optional[str]:
        """从问题中提取股票代码"""
        # 匹配 600519、600519.SH、SZ000858 等格式
        patterns = [
            r'(\d{6}\.(SH|SZ|BJ))',
            r'(SH|SZ|BJ)(\d{6})',
            r'(\d{6})',
        ]
        for pattern in patterns:
            match = re.search(pattern, question, re.IGNORECASE)
            if match:
                groups = match.groups()
                code = groups[0] if len(groups) == 1 or len(groups[0]) == 8 else f"{groups[1]}.{groups[0]}"
                if "." not in code and len(code) == 6:
                    if code.startswith("6"):
                        code = f"{code}.SH"
                    elif code.startswith(("0", "3")):
                        code = f"{code}.SZ"
                    elif code.startswith(("4", "8")):
                        code = f"{code}.BJ"
                return code
        return None

    def _extract_stock_name(self, question: str) -> Optional[str]:
        """从问题中提取股票名称（查数据库）"""
        from app.models.stock import StockBasic
        # 尝试匹配常见股票名称
        common_names = [
            "贵州茅台", "五粮液", "宁德时代", "比亚迪", "中国平安",
            "招商银行", "隆基绿能", "东方财富", "中信证券", "恒瑞医药",
            "海天味业", "美的集团", "格力电器", "万科", "中芯国际",
        ]
        for name in common_names:
            if name in question:
                stock = self.db.query(StockBasic).filter(StockBasic.stock_name == name).first()
                if stock:
                    return stock.stock_code

        # 从数据库模糊匹配
        for length in range(4, 1, -1):
            for i in range(len(question) - length + 1):
                fragment = question[i:i + length]
                stock = self.db.query(StockBasic).filter(StockBasic.stock_name == fragment).first()
                if stock:
                    return stock.stock_code
        return None

    def _build_stock_context(self, stock_code: str) -> str:
        """组装个股数据上下文"""
        parts = [f"## {stock_code} 相关数据\n"]

        # 基本信息
        from app.models.stock import StockBasic
        basic = self.db.query(StockBasic).filter(StockBasic.stock_code == stock_code).first()
        if basic:
            parts.append(f"**股票名称**: {basic.stock_name} | **市场**: {basic.market} | **行业**: {basic.industry or '未知'}\n")

        # 最新价格
        price = self.stock_service.get_latest_price(stock_code)
        if price:
            parts.append(f"**最新价格**: {price['close']}元 | **涨跌幅**: {price['change_pct']}% | **日期**: {price['date']}\n")
            parts.append(f"**开盘**: {price['open']} | **最高**: {price['high']} | **最低**: {price['low']} | **成交量**: {price['volume']}\n")

        # 财务指标
        fin = self.financial_service.get_financial_summary(stock_code)
        if fin:
            parts.append("\n**财务指标**:")
            for key, label in [
                ("pe_ttm", "PE(TTM)"), ("pb_lf", "PB"), ("roe_weighted", "ROE"),
                ("gross_margin", "毛利率"), ("net_margin", "净利率"),
                ("debt_ratio", "资产负债率"), ("revenue_growth", "营收增速"),
                ("profit_growth", "净利增速"), ("total_mv", "总市值"),
            ]:
                val = fin.get(key)
                if val is not None:
                    suffix = "%" if key in ("roe_weighted", "gross_margin", "net_margin", "debt_ratio", "revenue_growth", "profit_growth") else ""
                    parts.append(f"- {label}: {val}{suffix}")

        # 最近研报
        reports = self.report_service.get_reports(stock_code=stock_code, days=30, page_size=5)
        if reports.get("data"):
            parts.append("\n**近期研报**:")
            for r in reports["data"][:3]:
                parts.append(f"- [{r['org_name']}] {r['title']} ({r['publish_date']}) {r.get('rating', '')}")

        return "\n".join(parts)

    def _build_market_context(self) -> str:
        """组装市场概况上下文"""
        # 获取今日研报统计
        reports = self.report_service.get_reports(days=1, page_size=5)
        if reports.get("data"):
            parts = ["## 今日市场研报动态\n"]
            for r in reports["data"][:5]:
                parts.append(f"- [{r['org_name']}] {r['title']}")
            return "\n".join(parts)
        return ""

    def _call_llm(self, system_prompt: str, user_message: str, history: list = None) -> str:
        """调用大模型"""
        try:
            from openai import OpenAI

            client = OpenAI(
                api_key=settings.LLM_API_KEY,
                base_url=settings.LLM_BASE_URL,
            )

            messages = [{"role": "system", "content": system_prompt}]

            # 添加历史对话
            if history:
                for h in history[-5:]:  # 最近5轮
                    messages.append({"role": "user", "content": h.get("question", "")})
                    messages.append({"role": "assistant", "content": h.get("answer", "")})

            messages.append({"role": "user", "content": user_message})

            response = client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=messages,
                max_tokens=2000,
                temperature=0.7,
            )

            return response.choices[0].message.content

        except ImportError:
            return "❌ openai 库未安装，请执行: pip install openai"
        except Exception as e:
            logger.error(f"LLM调用失败: {e}")
            return f"❌ AI服务暂时不可用: {str(e)}"

    def chat(self, question: str, user_id: int = 0, history: list = None) -> dict:
        """智能问股主入口"""
        # 1. 意图识别 + 提取股票代码
        stock_code = self._extract_stock_code(question)
        if not stock_code:
            stock_code = self._extract_stock_name(question)

        # 2. 组装上下文
        context_parts = []

        if stock_code:
            context_parts.append(self._build_stock_context(stock_code))

        market_ctx = self._build_market_context()
        if market_ctx:
            context_parts.append(market_ctx)

        context = "\n\n".join(context_parts)

        # 3. 构建 Prompt
        system_prompt = """你是 StockAI 智能投研助手，专业的A股分析师。

你的能力：
- 分析个股基本面（PE/PB/ROE/毛利率等）
- 解读技术指标（MA/MACD/KDJ/RSI/BOLL）
- 整理卖方研报观点
- 回答A股相关问题

回答要求：
1. 基于提供的数据进行分析，不要编造数据
2. 结构化输出，使用标题、列表、加粗
3. 给出明确的观点和建议（注明仅供参考）
4. 如果数据不足，坦诚说明
5. 风险提示要到位
6. 回答简洁有力，不要废话

重要提示：所有分析仅供参考，不构成投资建议。"""

        if context:
            user_message = f"参考数据：\n{context}\n\n用户问题：{question}"
        else:
            user_message = question

        # 4. 调用 LLM
        answer = self._call_llm(system_prompt, user_message, history)

        # 5. 保存对话历史
        if user_id:
            from app.models.user import UserChatHistory
            chat_record = UserChatHistory(
                user_id=user_id,
                stock_code=stock_code or "",
                question=question,
                answer=answer,
            )
            self.db.add(chat_record)
            self.db.commit()

        return {
            "question": question,
            "answer": answer,
            "stock_code": stock_code,
            "has_data": bool(context),
        }

    def get_stock_dashboard(self, stock_code: str) -> dict:
        """生成个股AI决策仪表盘"""
        # 组装数据
        price = self.stock_service.get_latest_price(stock_code)
        fin = self.financial_service.get_financial_summary(stock_code)
        rating = self.financial_service.get_valuation_rating(fin)
        reports = self.report_service.get_reports(stock_code=stock_code, days=30, page_size=5)

        # 技术指标
        ma_data = self.stock_service.calc_ma(stock_code)
        macd_data = self.stock_service.calc_macd(stock_code)

        # 组装 Prompt
        context = self._build_stock_context(stock_code)

        system_prompt = """你是 StockAI 智能投研助手。请根据提供的数据，生成一份结构化的个股决策仪表盘报告。

输出格式（严格按照以下结构）：
## 综合评分
给出 0-100 的综合评分，以及一句话总结

## 核心结论
3-5 个要点，每个要点一行

## 支撑与压力
- 支撑位：XX元
- 压力位：XX元

## 亮点
列出 2-3 个积极因素

## 风险
列出 2-3 个风险因素

## 操作建议
给出简短的操作参考（仅供参考）

注意：所有分析仅供参考，不构成投资建议。"""

        answer = self._call_llm(system_prompt, context)

        return {
            "stock_code": stock_code,
            "report": answer,
            "price": price,
            "financial": fin,
            "rating": rating,
            "reports_count": reports.get("total", 0),
        }

    def get_chat_history(self, user_id: int, limit: int = 20) -> list:
        """获取对话历史"""
        from app.models.user import UserChatHistory
        records = (
            self.db.query(UserChatHistory)
            .filter(UserChatHistory.user_id == user_id)
            .order_by(UserChatHistory.created_at.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "question": r.question,
                "answer": r.answer,
                "stock_code": r.stock_code or "",
                "time": str(r.created_at),
            }
            for r in reversed(records)
        ]
