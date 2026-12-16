# 02 · 四大请求参数体系与 `Annotated` 校验解耦（深度图解版）

前端调后端 HTTP 接口时，传过来的数据无非藏在 **4 个口袋** 里：URL 路径里、URL 问号 `?` 后面、JSON 请求体里、或者传统表单 Form 里。在 Express 里你得分别写 `req.params`、`req.query`、`req.body`，还得自己引第三方库判空校验；而 **FastAPI 只看你函数参数的类型声明，就能全自动去对应的口袋掏数据、转类型、拦截非法入参并生成 Swagger 文档**！

运行方式：`cd 02_request_type` 执行 `uvicorn main:app --reload`，打开 http://127.0.0.1:8000/docs 边点 `Try it out` 边对照阅读。

---

## 0. 零基础第 0 步：FastAPI 是靠什么规则自动猜出数据在哪个口袋里的？

先看下面这张「四口袋自动分拣与 `Annotated` 三段式拆解总图」，10 秒看穿整章核心骨架：

![FastAPI 四口袋参数分拣与 Annotated 语法显微镜图](./README.assets/diagram_four_pockets_and_annotated.svg)

如上图左侧所示，哪怕你不写额外的 `Path()` / `Query()`，只要写出参数名与类型 `async def demo(book_id: int, page: int = 1, user: UserRegisterInput)`，FastAPI 就能按优先级自动认出 `book_id` 在路径花括号里、`page` 在 URL 问号后、`user`（继承自 `BaseModel`）在 JSON Body 里。那为什么还要套一层 `Annotated` 呢？看下面第 1 节拆解。

---

## 1. 语法显微镜：彻底拆穿 `Annotated[int, Path(gt=0)]` 这坨方括号！

你半年前学的是老写法：`book_id: int = Path(..., gt=0)`。老写法有个很讨厌的毛病——把校验器塞在了默认值 `=` 后面，而且还得写三个莫名其妙的点 `...`（代表必填）。

现代 FastAPI 官方统一推荐 **`Annotated`**（见 `main.py` 第 24、36~38 行）。别被这个单词吓到，来自标准库 `from typing import Annotated`（字面直译：“带附加批注的类型”），把它拆成 **「两格抽屉 + 右边默认值」** 一眼就懂：

```text
  参数名          第 1 格：给编辑器看的纯类型     第 2 格：给 FastAPI 看的校验便利贴      真正的默认值 (没写就代表必填!)
    │                     │                                │                              │
    ▼                     ▼                                ▼                              ▼
  page : Annotated[      int      ,       Query(ge=1, description="页码")       ]       = 1
```

> **🤔 高级前端必问疑惑：为什么在 `BaseModel` 类里写 `username: str = Field(...)`（用 `=` 接校验器），到了路由函数参数里却要把 `= 1` 挪到 `Annotated[...]` 方括号外面？**
> - 在 **`BaseModel` 类定义**里，`username: str = Field(default="匿名")` 是 Pydantic 专属的类属性声明语法，Pydantic 自己会解析 `Field(default=...)`。
> - 但在**普通 Python 函数参数列表** `async def get_news_list(page: ... = 1)` 里，等号 `=` 右边是 Python 原生语法规定的**真实默认参数值**！如果像老写法那样写成 `page: int = Query(1)`，VS Code 类型检查器会精神分裂：*“你明明声明 `page` 是 `int` 整数，怎么默认值赋了一个 `Query` 对象？！”*
> - 用 **`page: Annotated[int, Query(ge=1)] = 1`** 就彻底清爽解耦了：方括号第 1 格 `int` 和外面的 `= 1` 完美对齐（纯原生 Python 语法），而第 2 格 `Query(ge=1)` 作为附加便利贴专门留给 FastAPI 读取！如果没有外面的 `= 默认值`（如第 24 行 `book_id: Annotated[int, Path(gt=0)]`），就天然代表**必填参数**！

**常用数字与字符串校验开关速查（不用死记，用时扫一眼）**：
- 数字大小（英文首字母缩写）：
  - `gt=0`（**g**reater **t**han：严格 `> 0`）
  - `ge=1`（**g**reater or **e**qual：`>= 1`）
  - `lt=100`（`< 100`）、`le=100`（`<= 100`）
- 字符串长度：`min_length=2`、`max_length=50`、`pattern=r"^[a-z0-9_]+$"`（正则校验）。
- **如果传入的数据违反了任何一条？** 你的业务函数连一行都不会执行，FastAPI 直接在门口自动拦下并返回标准的 `HTTP 422 Unprocessable Entity` JSON，连哪个字段错了、为什么错都帮前端写得明明白白！

---

## 2. 路由顺序碰撞坑：为什么固定路由必须写在 `{动态路由}` 上面？

看 `main.py` 第 16~24 行：
```python
@app.get("/books/featured")        # ① 固定路径：必须在上面！
async def get_featured_book(): ...

@app.get("/books/{book_id}")       # ② 动态通配路径：必须在下面！
async def get_book(book_id: int): ...
```

**手算如果写反了会发生什么**：
FastAPI 的路由表是从上往下逐条比对的。如果你把 `/books/{book_id}` 写在第 1 条，当浏览器访问 `/books/featured` 时：
1. 第 1 条 `/books/{xxx}` 一看：“哟，前缀是 `/books/`，后面跟了一段字符串 `'featured'`，匹配成功！让我把 `'featured'` 转成 `book_id: int`！”
2. `'featured'` 转整数失败 ──► 当场报错 **`422: Input should be a valid integer`**！底下的 `get_featured_book` 永远没有机会被访问到！

---

## 3. 语法显微镜：多重继承枚举 `(str, Enum)`、JSON vs Form 与代码里的小细节

### ① 为什么 `class BookCategory(str, Enum):` 括号里居然传了两个父类？（`main.py` 第 10~13、30~31 行）

```python
class BookCategory(str, Enum):
    ai_agent = "ai-agent"
    webgl_shader = "webgl-shader"
    architecture = "architecture"
```
1. **1:1 对标 TypeScript**：等价于 TS 的字符串枚举 `enum BookCategory { AiAgent = "ai-agent", ... }`（或字面量联合类型 `'ai-agent' | 'webgl-shader' | 'architecture'`）。
2. **为什么括号里要同时写 `(str, Enum)`（Python 多重继承）？**
   - 继承 `Enum`（来自标准库 `from enum import Enum`）：赋予它“枚举约束能力”——如果前端乱传 `/categories/cooking`，不在上面 3 个选项里，FastAPI 在门口直接自动弹回 `422` 错误，且在 `/docs` 文档里自动渲染成爽快的**下拉选择框**！
   - 同时继承 `str`：告诉 Python 和 FastAPI *“我这个枚举的每一项本质上同时也是一个普通字符串 `str`”*，这样在转成 JSON 返回给前端时无需额外转换就能直接序列化！
3. **第 31 行 `category.value` 是什么？**
   - 当请求 `/categories/ai-agent` 进来时，FastAPI 会自动把字符串转成枚举实例 `BookCategory.ai_agent`（类实例，所以用**点号**访问属性）：
     - `category.name` 拿到的是等号左边的变量名 `"ai_agent"`；
     - **`category.value`** 拿到的是等号右边真正的业务字符串 **`"ai-agent"`**！

### ② 什么时候用 `BaseModel`（JSON），什么时候用 `Form`？
- 在你的 `packflow-ai` 以及 99% 的现代前后端分离应用里，**前端 `fetch / axios` 发请求一律走 `Content-Type: application/json`，后端一律写 `class XxxRequest(BaseModel)`**（支持多层嵌套对象、数组，表达力极强，路由里拿到的是类实例 `user`，用点号 **`user.username`** 取值，见 `main.py` 第 51 行）。
- `Form(...)` 只在两种特殊场景才用：① 对接老式 HTML `<form>` 或 OAuth2 标准密码流表单；② 同一个请求里既要上传二进制大文件（`UploadFile`）又要附带几个表单字段（因为传文件必须走 `multipart/form-data`，不能走纯 JSON）。

### ③ 扫清 `main.py` 里容易一头雾水的 3 个小语法细节
1. **竖线联合类型 `dict[str, int | str | None]`（第 39 行）**：Python 3.10+ 引入的 `|` 语法，**1:1 等于 TS 的 `Record<string, number | string | null>`**（表示字典的 key 是字符串，value 可能是整数、字符串或空值 `None`）。
2. **`@app.post("/register", status_code=201)`（第 48 行）**：RESTful 规范里，普通成功默认返回 `200 OK`，而“成功创建了一条新资源（如注册新用户、新建任务）”习惯返回语义更精准的 **`201 Created`**。
3. **第 60 行神秘的单下划线 `_ = len(password)` 是什么鬼？！**
   - 千万别把它当成前端的 `Lodash (_)`！
   - 在 Python 社区里，**单独一个下划线 `_` 是约定俗成的“垃圾桶 / 占位丢弃变量名”**（类似你在 TS 里为了消掉 ESLint `no-unused-vars` 报错而写的 `_password`）。这里演示登录接口收到了 `password` 参数，但为了安全不打印明文密码，又不想让编辑器报“变量 `password` 未使用”的黄线警告，所以象征性算一下长度扔进 `_` 里！

---

## 🎯 本章通关自检（5 题全量验收）

1. 下面这个参数声明中，它是必填还是可选？数据从哪个口袋取？允许传 `0` 吗？
   `limit: Annotated[int, Query(ge=1, le=50)] = 20`
2. 如果想用 `Annotated` 把上面的 `limit` 改成**无默认值的必填参数**，应该删掉哪一部分？
3. 如果你定义了 `@app.get("/users/{user_id}")` 在前，`@app.get("/users/me")` 在后，访问 `/users/me` 会发生什么？
4. 在 `class BookCategory(str, Enum): ai_agent = "ai-agent"` 中，路由拿到枚举实例 `category` 后，想取出字符串 `"ai-agent"` 该写什么？
5. 在 `packflow-ai` 里，前端发送对话请求 `{ "prompt": "生成咖啡盒", "pbr": { "roughness": 0.3 } }`，后端该用 `Query`、`Form` 还是 `Pydantic BaseModel` 接收？

<details>
<summary>👉 点击核对答案</summary>

1. 可选参数（因为方括号外末尾有默认值 `= 20`）；从 URL 问号后的 **Query 查询参数** 取；不允许传 `0`（因为 `ge=1` 要求 `>= 1`，传 `0` 会自动返回 422 错误）。
2. 直接删掉方括号外面的 `= 20`，写成 `limit: Annotated[int, Query(ge=1, le=50)]` 即为必填项！
3. `"me"` 会被上面的动态路由抢先捕获当成 `user_id` 处理（如果 `user_id` 是 `int` 则报 422 校验错误；如果是 `str` 则去查名叫 `"me"` 的用户），下面的 `/users/me` 永远进不去。必须把固定路由 `/users/me` 挪到上面。
4. 写 `category.value`（枚举实例用点号 `.value` 取真实字符串值）。
5. 必须用嵌套的 **`Pydantic BaseModel`**（JSON 请求体）。
</details>
