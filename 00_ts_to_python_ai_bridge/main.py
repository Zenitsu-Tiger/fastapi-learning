"""
00 - TypeScript 老手速通 Python AI 工程核心语法 (可直接运行验证)
运行方式: python 00_ts_to_python_ai_bridge/main.py
"""

import asyncio
from collections.abc import AsyncGenerator, Callable
from functools import wraps
import time
from typing import Any, TypedDict

from pydantic import BaseModel, Field


# =====================================================================
# 1. TypedDict (对标纯编译期 TS interface -> LangGraph State 常用)
# =====================================================================
class AgentState(TypedDict):
    query: str
    retrieved_titles: list[str]
    pbr_config: dict[str, float]


# =====================================================================
# 2. Pydantic BaseModel (对标 TS interface + Zod -> FastAPI / Tool Schema)
# =====================================================================
class MaterialPatch(BaseModel):
    roughness: float = Field(default=0.4, ge=0.0, le=1.0, description="粗糙度 0~1")
    metalness: float | None = Field(default=None, ge=0.0, le=1.0, description="金属度(可选)")


# =====================================================================
# 3. 装饰器 (@decorator) —— 模拟一个记录工具耗时的切面
# =====================================================================
def log_tool_time(fn: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        start = time.perf_counter()
        result = fn(*args, **kwargs)
        cost_ms = (time.perf_counter() - start) * 1000
        print(f"  [Tool Timer] {fn.__name__} 执行耗时: {cost_ms:.2f}ms")
        return result

    return wrapper


@log_tool_time
def build_pbr_uniforms(roughness: float, metalness: float | None = None) -> dict[str, float]:
    # 注意避坑: metalness 可能是 0.0，必须用 is not None 判断 (对标 TS 的 ??)
    safe_metalness = metalness if metalness is not None else 0.5
    return {"uRoughness": roughness, "uMetalness": safe_metalness}


# =====================================================================
# 4. 异步并发 (asyncio.gather) 与 异步流式生成器 (async def + yield)
# =====================================================================
async def mock_vector_search(keyword: str) -> list[dict[str, Any]]:
    await asyncio.sleep(0.05)
    raw_docs = [
        {"title": f"{keyword}-食品级白卡纸规范", "score": 0.93},
        {"title": "无关茶水间通知", "score": 0.21},
        {"title": f"{keyword}-UV局部烫金工艺", "score": 0.87},
    ]
    return raw_docs


async def mock_sse_stream(tokens: list[str]) -> AsyncGenerator[str, None]:
    """对标 JS: async function* —— FastAPI StreamingResponse 的核心数据源"""
    for token in tokens:
        await asyncio.sleep(0.03)
        yield token


async def main() -> None:
    print("=== Step 1: Pydantic 校验 & JSON Schema 自动生成 (供大模型 Tool 使用) ===")
    # 故意传入 metalness=0.0 测试 0 值陷阱防护
    patch = MaterialPatch(roughness=0.25, metalness=0.0)
    patch_dict = patch.model_dump()
    print("校验后字典:", patch_dict)
    print("自动生成的 JSON Schema 字段:", list(MaterialPatch.model_json_schema()["properties"].keys()))

    print("\n=== Step 2: 字典推导式注册工具 & **kwargs 字典解包动态调用 ===")
    tool_registry = {fn.__name__: fn for fn in [build_pbr_uniforms]}
    # **patch_dict 自动解包为 build_pbr_uniforms(roughness=0.25, metalness=0.0)
    uniforms = tool_registry["build_pbr_uniforms"](**patch_dict)
    print("生成的 Three.js Uniforms (验证 0.0 未被误覆盖):", uniforms)

    print("\n=== Step 3: asyncio.gather 并发检索 + 列表推导式过滤 (对标 Promise.all + filter/map) ===")
    docs_batch_1, docs_batch_2 = await asyncio.gather(
        mock_vector_search("咖啡盒"),
        mock_vector_search("外卖袋"),
    )
    high_score_titles = [
        d["title"] for d in (*docs_batch_1, *docs_batch_2) if d["score"] >= 0.8
    ]

    state: AgentState = {
        "query": "定制精品咖啡包装",
        "retrieved_titles": high_score_titles,
        "pbr_config": uniforms,
    }
    print("LangGraph 风格 TypedDict 状态:", state)

    print("\n=== Step 4: async for 消费异步生成器流 (模拟大模型打字机输出) ===")
    print("Stream 输出: ", end="")
    async for chunk in mock_sse_stream(["[思考完成] ", "已匹配 ", f"{len(high_score_titles)} 份工艺规范，", "PBR 材质已更新！"]):
        print(chunk, end="", flush=True)
    print("\n\n✅ 6 大核心语法全部验证通过！")


if __name__ == "__main__":
    asyncio.run(main())
