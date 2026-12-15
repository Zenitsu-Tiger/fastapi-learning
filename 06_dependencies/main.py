from collections.abc import AsyncGenerator
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query

app = FastAPI(title="06 - Depends 依赖注入三大核心模式")


# =====================================================================
# 模式 1: 抽离公共查询参数 (类比 React Custom Hook)
# =====================================================================
async def pagination_params(
    page: Annotated[int, Query(ge=1, description="页码")] = 1,
    page_size: Annotated[int, Query(ge=1, le=50, description="每页条数")] = 10,
) -> dict[str, int]:
    offset = (page - 1) * page_size
    return {"page": page, "limit": page_size, "offset": offset}


PaginationDep = Annotated[dict[str, int], Depends(pagination_params)]


# =====================================================================
# 模式 2: 子依赖链 (提取 Header -> 校验身份与积分额度)
# =====================================================================
async def extract_api_key(
    x_api_key: Annotated[str | None, Header(description="测试密钥请填: lyoko-dev-key")] = None,
) -> str:
    if not x_api_key:
        raise HTTPException(status_code=401, detail="缺少 X-API-Key 请求头")
    return x_api_key


async def get_current_user(
    api_key: Annotated[str, Depends(extract_api_key)],
) -> dict[str, Any]:
    mock_users = {
        "lyoko-dev-key": {"user_id": "u_01", "role": "pro", "credits": 120},
    }
    user = mock_users.get(api_key)
    if not user:
        raise HTTPException(status_code=403, detail="无效的 API Key")
    return user


CurrentUserDep = Annotated[dict[str, Any], Depends(get_current_user)]


# =====================================================================
# 模式 3: 带 yield 的异步资源生命周期托管 (数据库 Session 标准模板)
# =====================================================================
class MockAsyncDBSession:
    def __init__(self) -> None:
        self.closed = False

    async def query_tasks(self, user_id: str, limit: int, offset: int) -> list[dict[str, Any]]:
        return [
            {"task_id": i, "owner": user_id, "type": "3d_pbr_render"}
            for i in range(offset + 1, offset + min(limit, 3) + 1)
        ]

    async def close(self) -> None:
        self.closed = True


async def get_db_session() -> AsyncGenerator[MockAsyncDBSession, None]:
    session = MockAsyncDBSession()
    try:
        # yield 把 session 交给路由函数使用
        yield session
    finally:
        # 无论路由正常返回还是抛异常，finally 都会确保连接被关闭！
        await session.close()


DBSessionDep = Annotated[MockAsyncDBSession, Depends(get_db_session)]


# =====================================================================
# 业务路由：一行签名同时组合注入【用户鉴权 + 数据库连接 + 分页参数】
# =====================================================================
@app.get("/agent/tasks")
async def list_agent_tasks(
    user: CurrentUserDep,
    db: DBSessionDep,
    page_cfg: PaginationDep,
) -> dict[str, Any]:
    tasks = await db.query_tasks(
        user_id=user["user_id"],
        limit=page_cfg["limit"],
        offset=page_cfg["offset"],
    )
    return {
        "current_user": user,
        "pagination": page_cfg,
        "items": tasks,
    }
