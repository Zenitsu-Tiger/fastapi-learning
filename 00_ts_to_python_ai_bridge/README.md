# 00 · TypeScript 老手速通 Python AI 工程核心语法（深度图解版）

之前在 `python-learning` 里你学过 `if / for / def / class` 基础语法，但一旦打开真正的 AI Agent 项目（如《Hello-Agents》或 `LangGraph`），满屏都是 `TypedDict`、`BaseModel`、`**kwargs`、`[x for x in ...]`、`@decorator`、`async def ... yield`。

之所以看到它们会发虚，**不是因为逻辑难，而是 Python 有 6 个高频「语法糖缩写」跟 JS/TS 长相差异很大**。这一章我们像之前拆解 `THREE.Matrix4` 一样，**不跳步、不默认你懂任何高级语法，把这 6 个语法逐字符剥开，和你的 6 年 TypeScript 肌肉记忆做 1:1 焊死对接**！

本章配套完整可运行代码 `main.py`，在根目录执行 `.\.venv\Scripts\python.exe 00_ts_to_python_ai_bridge\main.py` 即可逐段观察输出。

---

## 0. 零基础第 0 步：先改掉 2 个 JS 肌肉记忆（30 秒建立 Python 语感）

看下面所有代码前，先记住 Python 和 JS 最直观的两个外观区别：

1. **没有大括号 `{}`，全靠「冒号 `:` + 缩进 4 个空格」分块**：在 JS 里写 `{ ... }` 的地方，Python 一律写成 `:` 然后换行缩进。缩进退回来，就代表代码块结束了。
2. **命名规矩（PEP 8）**：
   - 类名跟 TS 一样用大驼峰：`class MaterialPatch:`
   - **函数名、变量名、字段名一律用下划线 `snake_case`**（`build_pbr_uniforms`、`page_size`），不要写成 JS 的小驼峰 `buildPbrUniforms`。
   - 空值不叫 `null` / `undefined`，统一只有 **`None`**；布尔值首字母必须大写：**`True` / `False`**。
3. **半年前 `python-learning` 基础语法 30 秒唤醒表**（看完这张表，`python-learning` 就可以彻底封存不看了）：

| 你写了 6 年的 JS / TS | 对应的 Python 基础写法 | 一句话提醒 |
| :--- | :--- | :--- |
| `` `名字是 ${name}` `` | `f"名字是 {name}"` | 引号前加字母 `f`，花括号里直接放变量或表达式 |
| `else if (a && !b \|\| c)` | `elif a and not b or c:` | 没有圆括号，逻辑词直接写英文单词 `and / or / not` |
| `arr.length` / `arr.push(x)` | `len(arr)` / `arr.append(x)` | 求长度统一套全局函数 `len()`（字符串、数组、字典通用） |
| `for (const item of arr)` | `for item in arr:` | 如需同时拿下标：`for idx, item in enumerate(arr):` |
| `try { ... } catch (e) { ... }` | `try: ... except Exception as e: ...` | 抛异常跟 JS 一样意思，只是单词从 `throw` 换成 `raise` |
| `constructor(x) { this.x = x }` | `def __init__(self, x): self.x = x` | 类的实例方法第 1 个参数永远显式写 `self`（等于 JS 的 `this`） |
3. **半年前 `python-learning` 基础语法 30 秒唤醒卡（看完这张表，旧仓库彻底不用回翻）**：

| 你写了 6 年的 JS / TS | Python 等价写法 | 一句话提醒 |
| :--- | :--- | :--- |
| `` `你好 ${name}` `` | `f"你好 {name}"` | 字符串引号前加 `f`，里面直接写 `{变量}`（千万别在 FastAPI 路由路径前加 `f`！） |
| `else if (a && !b \|\| c)` | `elif a and not b or c:` | 没有括号，逻辑词直接写英文单词 `and` / `or` / `not` |
| `arr.push(x)` / `arr.length` | `arr.append(x)` / `len(arr)` | 判断元素在不在数组/字典里直接写：`if x in arr:` |
| `for (const item of arr)` | `for item in arr:` | 需要拿下标时写：`for idx, item in enumerate(arr):` |
| `constructor(x) { this.x = x }` | `def __init__(self, x): self.x = x` | 类方法的第 1 个参数永远显式写 `self`（对应 JS 的 `this`），继承调父类写 `super().__init__()` |
| `try {} catch (e) {} finally {}` | `try: ... except ValueError as e: ... finally: ...` | `catch` 在 Python 里叫 `except`，抛出异常叫 `raise`（对应 `throw`） |

---

## 1. 类型系统：TS 的 `interface` 在 Python 里裂变成了哪两个东西？

**一句话结论**　Python 写 AI Agent 时，**内部传状态用 `TypedDict`（本质就是普通字典 `dict`，用 `d["key"]` 取值）**；**对外收发接口或给大模型定义工具参数用 `Pydantic BaseModel`（自带运行时自动校验，用 `obj.key` 点号取值）**。

### ① 为什么 Python 的字典取值不能直接 `d.title`，非要写 `d["title"]`？

这是 JS 转 Python 第一天最别扭的地方！
- 在 JS 里，对象 `{ title: "A" }` 既能写 `obj.title` 也能写 `obj["title"]`。
- 在 Python 里，花括号 `{"title": "A"}` 叫 **字典（`dict`）**，**普通字典绝不能用点号 `d.title` 取值（会直接报错 `AttributeError`），必须用方括号 `d["title"]` 或安全取值 `d.get("title")`**！只有 **类的实例对象** 才能用 `obj.title`。

### ② `TypedDict` vs `Pydantic BaseModel` 深度对比（为什么两个都要会？）

直接看对比解剖图：

```text
【场景 A：LangGraph 内部节点传状态】 —— 数据已经是自己人算好的，追求零开销
   class AgentState(TypedDict):          ──► 运行时它就是 100% 普通 dict！
       query: str                            创建：state = {"query": "咖啡盒"}
       step: int                             取值：state["query"]  (不能用点号!)
                                             特点：不做运行时拦截，纯粹给编辑器代码补全用（= TS interface）

【场景 B：FastAPI 接口入参 / 大模型 Tool 参数】 —— 外部传来的不可信数据，必须严查！
   class MaterialPatch(BaseModel):       ──► 运行时它是带安检门的实例对象（= TS interface + Zod）！
       roughness: float = Field(ge=0, le=1)  创建：patch = MaterialPatch(roughness="0.25")
                                                  ↑ 字符串 "0.25" 会被自动转成浮点数 0.25；若传 -5 当场报错拦截！
                                             取值：patch.roughness  (用点号!)
```

**`Pydantic BaseModel` 在 AI Agent 开发里最值钱的 3 个内置绝招**（看 `main.py` 第 73~76 行）：
1. **`patch.model_dump()`**：把类实例一键变回普通 Python 字典 `{'roughness': 0.25, 'metalness': 0.0}`。
2. **`MaterialPatch.model_validate_json(json_str)`**：把大模型吐出来的 JSON 字符串一步校验并转成强类型对象。
3. **`MaterialPatch.model_json_schema()`**：**AI 开发王炸功能！** 你不用手写几十行恶心的大模型 Function Calling JSON Schema 描述，定义一个 `BaseModel` 调一下这个方法，标准 Schema 自动生成！

---

## 2. 解构与动态调函数：JS 的 `{...obj}` 对应 Python 的 `**kwargs` 双星号解包

**一句话结论**　在 Python 里，把一个字典前面加上两颗星 **`**dict`**，就等于**把字典里的花括号拆掉，变成 `key1=val1, key2=val2` 的具名参数塞进函数里**——这是所有 AI Agent 动态调用本地工具函数的核心语法！

### 为什么写 Agent 一定会遇到 `**` 双星号？我们一步步推演：

假设你写了一个本地工具函数：
```python
def build_pbr_uniforms(roughness: float, metalness: float | None = None) -> dict:
    ...
```
当用户对大模型说“把粗糙度调成 0.25，金属度调成 0”，大模型不会直接跑 Python，大模型只会给你返回一段 **JSON 字符串**：
`'{"roughness": 0.25, "metalness": 0.0}'`

你用 `args_dict = json.loads(...)` 解析后，手里拿到的是**一个字典** `{"roughness": 0.25, "metalness": 0.0}`。
注意！在 Python 里：
- ❌ **错误调法**：`build_pbr_uniforms(args_dict)` —— Python 会把**整个字典**当成第 1 个参数 `roughness` 传进去，直接报错！
- ❌ **笨拙调法**：`build_pbr_uniforms(args_dict["roughness"], args_dict["metalness"])` —— 如果你有 20 个不同参数名字的工具函数，难道写 20 个 `if/else` 手动掏字段？
- ✅ **Python 标准双星号解包**：`build_pbr_uniforms(**args_dict)`！

看解释器底层在 0.001 毫秒内帮你做的展开动作：

```text
你写的代码：     build_pbr_uniforms( **{"roughness": 0.25, "metalness": 0.0} )
                                      │
                        ** 双星号把字典拆成 key=value 对
                                      ▼
实际等价执行：   build_pbr_uniforms( roughness=0.25, metalness=0.0 )
```

**顺手记住双星号的第 2 个用途（1:1 对应 JS 展开运算符 `...`）**：
```python
# JS:  const merged = { ...dictA, ...dictB, extra: 1 }
merged = {**dict_a, **dict_b, "extra": 1}   # 后面的同名 key 自动覆盖前面的
```
（注：同理，**单星号 `*list`** 用于拆开数组/元组，完全对应 JS 数组的 `[...arr1, ...arr2]`，见 `main.py` 第 91 行 `(*docs_batch_1, *docs_batch_2)`。）

---

## 3. 数组高阶操作：3 秒看懂 Python「倒装语序」推导式

在 JS 里你天天写链式调用：
```ts
// TypeScript
const titles = docs.filter(d => d.score >= 0.8).map(d => d.title);
```
Python 程序员几乎不写 `map/filter`，而是浓缩成一行**列表推导式（List Comprehension）**。初学者看着眼晕，只是因为它的语序把“最终要吐出的结果”提到了最前面：

```text
  ┌────────── ③ 最后变出什么 (JS 的 .map)
  │              ┌────────── ① 遍历谁 (数据源)
  │              │                   ┌────────── ② 留下谁 (JS 的 .filter，可省略)
  ▼              ▼                   ▼
[ d["title"]   for d in docs   if d["score"] >= 0.8 ]
```

**阅读口诀**：看推导式时，**眼睛先看中间的 `for d in docs`（①），再看右边的 `if` 过滤条件（②），最后看最左边要提取什么（③）**！

如果把外面的方括号 `[...]` 换成花括号 `{ key: val for ... }`，就变成了**字典推导式**。看 `main.py` 第 80 行这句极优雅的 Agent 工具自动注册代码：
```python
tool_registry = {fn.__name__: fn for fn in [build_pbr_uniforms]}
# 自动生成字典: {"build_pbr_uniforms": <函数本体>}
# 配合上面的 ** 解包，一行就能实现任意工具动态分发: tool_registry[tool_name](**tool_args)
```

---

## 4. 装饰器 `@` 与上下文管理器 `with`：揭开语法糖底裤

### ① `@decorator` 到底干了什么？

你在 `main.py` 第 45 行看到：
```python
@log_tool_time
def build_pbr_uniforms(...):
    ...
```
头顶戴个 `@log_tool_time` 没有任何神秘魔法，它**100% 等价于在函数定义完后追加了一行重新赋值**：
```python
build_pbr_uniforms = log_tool_time(build_pbr_uniforms)
```
也就是把原函数塞进高阶函数 `log_tool_time` 里包了一层计时逻辑（`wrapper`），再把包好的新函数挂回同名变量上！
以后你在 FastAPI 里看到 `@app.get("/books")`，或者在 MCP 里看到 `@mcp.tool()`，全都是用这同一个套路**把你的函数顺手登记到框架的路由表/工具表里**。

### ② `with` / `async with` 是干嘛的？

在 JS 里打开文件流或数据库连接，为了防止中间报错忘了关连接导致内存泄漏，你得写冗长的 `try { ... } finally { await client.close() }`。
Python 用 **`with`（同步）** 和 **`async with`（异步）** 把 `try...finally` 自动化了：
```python
async with httpx.AsyncClient() as client:
    resp = await client.get("https://...")
# 只要代码走出上面这层缩进（哪怕中间抛了异常崩溃），Python 保证自动执行 await client.aclose()！
```

---

## 5. 异步并发与流式生成器：`asyncio.gather` 与 `async def ... yield`

1. **并发跑多个异步任务（= JS `Promise.all`）**：
   - JS：`const [a, b] = await Promise.all([taskA(), taskB()])`
   - Python：`a, b = await asyncio.gather(task_a(), task_b())`（见 `main.py` 第 86 行）。
2. **异步生成器 `async def` + `yield`（= JS `async function*`，大模型打字机流式核心！）**：
   理解 `return` 和 `yield` 的唯一区别：
   ```text
   普通函数 (return)：  攒齐全部 500 个字 ──────────────────────► 一次性交卷，函数彻底结束销毁
   生成器函数 (yield)： 蹦出第1个词 ─► yield 吐出去并【原地冻结暂停】
                        外部要下一个 ─► 从刚才暂停处醒来，蹦出第2个词 ─► yield 吐出去并【再次暂停】...
   ```
   消费这个异步流时，不用普通 `for`，而是加个 `async` 写成 **`async for chunk in mock_sse_stream(...):`**（完全对应 JS 的 `for await (const chunk of stream)`）。这就是第 `09` 章和 `packflow-ai` 流式接口的底层心脏！

---

## 6. 跨语言必避的 3 个隐蔽大坑（尤其第 1 个在 Three.js 业务里极易中招！）

1. **数字 `0` / `0.0` 假值误判坑（Python 的 `or` ≠ TS 的 `??`！）**：
   - 假设前端传给后端 Three.js 材质参数 `metalness = 0.0`（完全非金属，比如纸盒）。
   - 如果你按 JS 老习惯写默认兜底：`m = metalness or 0.5`，在 Python 里 **`0`、`0.0`、`""`、`[]`、`{}` 全都会被判为 `False`**，结果用户明明传了 `0.0`，却被你的 `or` 强行篡改成了 `0.5`！
   - **铁律**：当 `0` 或空字符串是合法业务值时，**必须显式写 `if metalness is not None`**（三元表达式写法：`m = metalness if metalness is not None else 0.5`，见 `main.py` 第 48 行实测）。
2. **Python 三元表达式语序**：
   - TS：`cond ? A : B`
   - Python：**`A if cond else B`**（先写正常结果 `A`，再补条件 `if cond`，最后写兜底 `else B`）。
3. **`if __name__ == "__main__":` 门卫**：
   - 当你直接运行 `python main.py` 时，内置变量 `__name__` 的值是 `"__main__"`，门卫放行；当别的文件 `import main` 时，`__name__` 是 `"main"`，门卫拦住测试代码不让它乱跑。

---

## 🎯 本章通关自检（能答出这 3 题说明你已 100% 吃透）

1. 大模型返回了工具名 `fn_name = "calc"` 和字典 `args = {"w": 10, "h": 20}`，已知 `tools = {"calc": calc}`，怎么用一行 Python 动态调用它？
2. `LangGraph` 定义状态图节点共享的 `State` 一般用 `TypedDict`，在节点函数里该写 `state.query` 还是 `state["query"]`？
3. 用户传入 `roughness = 0.0`，为什么不能写 `r = roughness or 0.4`？正确写法是什么？

<details>
<summary>👉 点击核对答案</summary>

1. `result = tools[fn_name](**args)`（双星号把字典解包为关键字参数 `w=10, h=20`）。
2. 必须写 `state["query"]`（`TypedDict` 在运行时就是普通 Python `dict`，不支持点号属性访问）。
3. 因为 `0.0` 在 Python 布尔判断中为假，`0.0 or 0.4` 会错误返回 `0.4`。正确写法：`r = roughness if roughness is not None else 0.4`。
</details>
