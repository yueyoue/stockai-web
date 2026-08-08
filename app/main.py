from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from app.config import settings
from app.routers import auth, stock, financial, report, watchlist, chat
from app.tasks.scheduler import init_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    init_scheduler()
    yield
    stop_scheduler()


app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION, lifespan=lifespan)

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

app.include_router(auth.router, prefix="/auth", tags=["认证"])
app.include_router(stock.router, prefix="/api/stock", tags=["行情"])
app.include_router(financial.router, prefix="/api/financial", tags=["基本面"])
app.include_router(report.router, prefix="/api/report", tags=["研报"])
app.include_router(watchlist.router, prefix="/api/watchlist", tags=["自选股"])
app.include_router(chat.router, prefix="/api/chat", tags=["AI问股"])


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(
        "index.html", {"request": request, "title": "StockAI - A股智能投研平台", "app_name": settings.APP_NAME}
    )


@app.get("/stock/{stock_code}", response_class=HTMLResponse)
async def stock_page(request: Request, stock_code: str):
    return templates.TemplateResponse(
        "stock.html", {"request": request, "title": f"{stock_code} - StockAI", "stock_code": stock_code}
    )


@app.get("/watchlist", response_class=HTMLResponse)
async def watchlist_page(request: Request):
    return templates.TemplateResponse(
        "watchlist.html", {"request": request, "title": "自选股 - StockAI"}
    )


@app.get("/reports", response_class=HTMLResponse)
async def reports_page(request: Request):
    return templates.TemplateResponse(
        "reports.html", {"request": request, "title": "研报频道 - StockAI", "app_name": settings.APP_NAME}
    )


@app.get("/chat", response_class=HTMLResponse)
async def chat_page(request: Request):
    return templates.TemplateResponse(
        "chat.html", {"request": request, "title": "AI问股 - StockAI"}
    )


@app.get("/health")
async def health_check():
    return {"status": "ok", "version": settings.APP_VERSION}
