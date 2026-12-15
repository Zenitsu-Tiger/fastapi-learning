from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import time

from fastapi import FastAPI


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # --- 服务启动时执行 (例如初始化全局 AsyncOpenAI / Redis 连接池) ---
    app.state.started_at = time.time()
    print("[Lifespan] FastAPI 服务启动，资源初始化完成")
    yield
    # --- 服务关闭时执行 (优雅释放连接，防止内存/连接泄漏) ---
    print("[Lifespan] FastAPI 服务关闭，资源已清理")


app = FastAPI(
    title="01 - FastAPI 基础与协程模型",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/")
async def root() -> dict[str, str]:
    """纯内存或含 await 异步 I/O 的接口 -> 标准 async def"""
    return {"message": "Hello FastAPI", "docs_url": "/docs"}


@app.get("/sync-blocking-demo")
def sync_task_in_threadpool() -> dict[str, str]:
    """
    内部含有同步阻塞调用 (如 time.sleep / 同步文件解析) -> 必须用普通 def！
    FastAPI 会自动在外部线程池执行它，不会阻塞主事件循环的其他并发请求。
    """
    time.sleep(0.05)
    return {"mode": "threadpool", "note": "同步阻塞逻辑用普通 def 才不会卡死主事件循环"}
