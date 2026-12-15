# 00 - TypeScript 老手 60 分钟速通 Python AI 工程核心语法

> **本章定位**：专为拥有 6 年 JS/TS 全栈经验的开发者定制。不讲 `if/for` 入门废话，直接用 **TypeScript ↔ Python 左右对照**，一次性打通阅读《Hello-Agents》、编写 `FastAPI` 流式接口与 `LangGraph` 状态机天天必用的 **6 个现代 Python 核心语法与避坑点**。

---

## 1. 类型系统：`interface` 对应谁？（`TypedDict` vs `Pydantic BaseModel`）

写 AI Agent 时你会同时见到这两种“像 TS `interface`”的东西，分工非常明确：

| 场景 | Python 工具 | 对标前端概念 | 核心特点与用途 |
| :--- | :--- | :--- | :--- |
| **内部状态传递**（如 `LangGraph` 的 `State`） | `TypedDict` | 纯编译期 TS `interface` | **运行时它就是普通 `dict`**（用 `state["messages"]` 取值），零性能损耗，仅用于类型提示。 |
| **外部边界校验**（如 `FastAPI` 接口、大模型 Tool 参数） | `Pydantic BaseModel` | `TS interface` + `Zod` 运行时校验 | **运行时自动校验并转换类型**（用 `user.username` 点号取值），自带 `.model_dump()` 转字典、`.model_json_schema()` 一键生成大模型 Function Calling 所需的 JSON Schema！ |

```python
from typing import TypedDict
from pydantic import BaseModel, Field

# 1. TypedDict —— LangGraph 定义图状态的标准写法（取值用 d["step"]）
class AgentGraphState(TypedDict):
    messages: list[dict[str, str]]
    step: int

# 2. Pydantic BaseModel —— FastAPI & 大模型 Tool 参数校验标准写法（取值用 box.width_mm）
class BoxSpec(BaseModel):
    width_mm: float = Field(gt=0, description="宽度(mm)")
    finish: str = "matte"
```

---

## 2. 对象解构与动态调函数：`{...obj}` ↔ `**kwargs` 字典解包

在 Agent 的 **Tool Calling（工具调用）** 代码里，大模型返回的是 JSON 字符串 `'{"width_mm": 120, "finish": "gloss"}'`，解析成 Python 字典 `args` 后，怎么优雅传给函数 `calc_box(width_mm, finish)`？

* **JS / TS 写法**：`const res = toolMap[fnName](argsObj)`（JS 习惯传单个配置对象解构）或 `{ ...objA, ...objB }`
* **Python 写法**：**双星号 `**dict` 解包为关键字参数**！

```python
def calc_box(width_mm: float, finish: str = "matte") -> str:
    return f"{width_mm}mm ({finish})"

raw_args = {"width_mm": 140, "finish": "soft_touch"}

# **raw_args 等价于 calc_box(width_mm=140, finish="soft_touch")
print(calc_box(**raw_args))

# 合并两个字典（完全等价于 JS 的 { ...a, ...b }）
merged = {**raw_args, "finish": "metallic"}
```

---

## 3. 数组高阶操作：`.filter().map()` ↔ 列表/字典推导式

Python 几乎不写 `list.map(...).filter(...)`，而是用一行**推导式（Comprehension）**：

```python
docs = [
    {"id": 1, "title": "PBR 材质规范", "score": 0.91},
    {"id": 2, "title": "闲聊记录", "score": 0.42},
    {"id": 3, "title": "瓦楞纸克重标准", "score": 0.86},
]

# TS: docs.filter(d => d.score >= 0.8).map(d => d.title)
top_titles = [d["title"] for d in docs if d["score"] >= 0.8]

# 字典推导式 —— Agent 开发神器：一行代码把多个工具函数自动注册成 {函数名: 函数本体} 映射表！
TOOL_REGISTRY = {fn.__name__: fn for fn in [calc_box]}
```

---

## 4. 装饰器与上下文管理器：`@decorator` 与 `with / async with`

1. **装饰器 `@`**：你在 FastAPI 看到的 `@app.get("/books")` 或 MCP 里的 `@mcp.tool()`，本质就是 JS 的高阶函数包装 `fn = registerRoute("/books")(fn)`，把原函数注册到框架路由表里。
2. **`with` / `async with`（自动 `try...finally` 释放资源）**：
   * 同步读文件/开资源用 `with open(...) as f:`；
   * 异步调外部大模型 HTTP 接口或连数据库用 `async with httpx.AsyncClient() as client:` —— 离开缩进块时无论是否报错，自动关闭连接防内存泄漏。

---

## 5. 异步并发与流式打字机：`Promise.all` & `async function*` ↔ `asyncio.gather` & `async yield`

这是 **FastAPI 写大模型 SSE 流式接口**最核心的一块：

* **并发请求（对标 `await Promise.all([p1, p2])`）**：
  ```python
  import asyncio
  res1, res2 = await asyncio.gather(fetch_rag(), fetch_memory())
  ```
* **异步生成器（对标 JS `async function*` + `for await...of`）**：
  只要一个 `async def` 函数内部出现了 **`yield`**，它就变成了一个异步流（`AsyncGenerator`），可以直接塞给 FastAPI 的 `StreamingResponse` 实现像 ChatGPT 一样一个字一个字往前端吐数据！
  ```python
  from collections.abc import AsyncGenerator

  async def fake_llm_stream() -> AsyncGenerator[str, None]:
      for token in ["正在", "生成", " 3D ", "包装方案..."]:
          await asyncio.sleep(0.1)
          yield f"data: {token}\n\n"
  ```

---

## 6. 前端转 Python 最容易踩的 3 个隐蔽坑

1. **`0` 与空值判断陷阱（JS `??` vs Python `or`）**：
   * 在 Three.js 传材质参数时，`metalness = 0.0` 是合法值！
   * ❌ 错误：`m = req_metalness or 0.5`（Python 里 `0.0` 是假值，会被误覆盖成 `0.5`！）
   * ✅ 正确：`m = req_metalness if req_metalness is not None else 0.5`（对标 TS 的 `reqMetalness ?? 0.5`）。
2. **文件路径永远别写 `"./A.jpg"`**：
   * 相对路径取决于你在哪个文件夹敲命令。统一用 `from pathlib import Path; BASE_DIR = Path(__file__).resolve().parent`（对标 Node 的 `__dirname`）。
3. **入口保护 `if __name__ == "__main__":`**：
   * 测试代码一定要放在 `if __name__ == "__main__":` 下面，否则别的 `.py` 文件 `import` 你这个文件时，顶层测试代码会被当场执行一遍。

---

## 运行本章全功能交互演示

在项目根目录激活 `.venv` 后直接运行：

```bash
python 00_ts_to_python_ai_bridge/main.py
```
