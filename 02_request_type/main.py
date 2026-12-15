from enum import Enum
from typing import Annotated

from fastapi import FastAPI, Form, Path, Query
from pydantic import BaseModel, Field

app = FastAPI(title="02 - 四大请求参数体系")


class BookCategory(str, Enum):
    ai_agent = "ai-agent"
    webgl_shader = "webgl-shader"
    architecture = "architecture"


# 注意顺序：固定路径 /books/featured 必须写在动态路径 /books/{book_id} 前面
@app.get("/books/featured")
async def get_featured_book() -> dict[str, str]:
    return {"title": "Hello-Agents & Book of Shaders"}


@app.get("/books/{book_id}")
async def get_book(
    book_id: Annotated[int, Path(gt=0, le=1000, description="图书 ID (1~1000)")],
) -> dict[str, int | str]:
    return {"book_id": book_id, "title": f"Book #{book_id}"}


@app.get("/categories/{category}")
async def get_by_category(category: BookCategory) -> dict[str, str]:
    return {"category": category.value, "tip": "枚举类型会在 Swagger 自动生成下拉选项"}


@app.get("/news/list")
async def get_news_list(
    page: Annotated[int, Query(ge=1, description="页码")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="每页条数")] = 10,
    keyword: Annotated[str | None, Query(max_length=50, description="可选搜索词")] = None,
) -> dict[str, int | str | None]:
    return {"page": page, "page_size": page_size, "keyword": keyword}


class UserRegisterInput(BaseModel):
    username: str = Field(min_length=2, max_length=50, description="用户名")
    password: str = Field(min_length=8, max_length=50, description="密码(至少8位)")


@app.post("/register", status_code=201)
async def register(user: UserRegisterInput) -> dict[str, str]:
    # 绝不在响应或日志中回显 user.password 明文
    return {"username": user.username, "status": "registered"}


@app.post("/login")
async def login(
    username: Annotated[str, Form(min_length=2)],
    password: Annotated[str, Form(min_length=8)],
) -> dict[str, str]:
    # 此处仅演示 Form 表单接收 (需安装 python-multipart)
    _ = len(password)
    return {"username": username, "token_type": "bearer"}
