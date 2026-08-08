from fastapi import APIRouter

router = APIRouter()


@router.get("/login")
async def login_page():
    return {"msg": "登录页面 - 待开发"}


@router.post("/login")
async def login(username: str, password: str):
    return {"msg": f"登录成功: {username}", "status": "ok"}


@router.get("/register")
async def register_page():
    return {"msg": "注册页面 - 待开发"}
