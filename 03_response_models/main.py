from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

app = FastAPI(title="03 - 响应模型与敏感字段过滤")

# 锚定当前 main.py 所在文件夹 (对标 Node.js 的 __dirname)
BASE_DIR = Path(__file__).resolve().parent


class NewsOut(BaseModel):
    news_id: int
    title: str
    content: str


class UserCreateIn(BaseModel):
    username: str
    email: str
    password: str  # 输入包含密码


class UserPublicOut(BaseModel):
    username: str
    email: str  # 输出模型不含 password，FastAPI 会自动过滤剔除密码！


@app.get("/")
async def root() -> dict[str, str]:
    return {"message": "Response Models Demo"}


@app.post("/users", response_model=UserPublicOut, status_code=201)
async def create_user(user_in: UserCreateIn) -> dict[str, str]:
    # 即便直接把包含 password 的字典返回，response_model=UserPublicOut 也会自动剥离 password！
    raw_db_record = {
        **user_in.model_dump(),
        "internal_secret": "never_exposed",
    }
    return raw_db_record


@app.get("/html", response_class=HTMLResponse)
async def get_html() -> str:
    return "<h1>Hello FastAPI HTMLResponse</h1>"


@app.get("/image", response_class=FileResponse)
async def get_image() -> FileResponse:
    image_path = BASE_DIR / "A.jpg"
    if not image_path.exists():
        raise HTTPException(status_code=404, detail="图片文件不存在")
    return FileResponse(image_path)


# ⚠️ 避坑警示：千万不要写成 @app.get(f"/news/{id}")！加了 f 会把 Python 内置函数 id() 当场求值！
@app.get("/news/{news_id}", response_model=NewsOut)
async def get_news(news_id: int) -> dict[str, int | str]:
    valid_ids = {1, 2, 3, 4, 5, 6}
    if news_id not in valid_ids:
        raise HTTPException(status_code=404, detail=f"新闻 ID={news_id} 不存在 (仅支持 1~6)")
    return {
        "news_id": news_id,
        "title": f"AI Agent 工程周刊 #{news_id}",
        "content": "使用 PostgreSQL + pgvector 构建轻量级混合检索知识库。",
        "draft_internal_note": "此字段不在 NewsOut 中，会被自动过滤掉",
    }
