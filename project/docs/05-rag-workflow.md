# 05 - RAG 工作流设计

> 本文档描述基于 Dify 编排的 RAG 工作流，包括文档预处理、向量索引、意图分流、权限过滤、答案生成与错误处理。脚本与配置位于 [rag_kb/](../rag_kb/)。

## 一、RAG 流程概览

```
用户问题
   │
   ▼
┌──────────────────────────────────────────┐
│  ① 意图识别与问题改写 (llm_rewrite)        │
│  识别 问候/政策/流程/数据操作 四类意图       │
└──────────────────┬───────────────────────┘
                   ▼
┌──────────────────────────────────────────┐
│  ② JSON 容错解析 (code_parse)             │
│  提取意图与改写后问题，解析失败兜底为 policy │
└──────────────────┬───────────────────────┘
                   ▼
        ┌────── 条件分支（if_intent / if_dataop）
        ▼
  问候分支 ──► llm_greeting ──► end_greeting
  数据操作 ──► tmp_dataop ──► end_dataop
  政策/流程 ──► ③ 权限过滤 (code_permission)
                   ▼
        ┌────────────────────────────────────┐
        │  ④ 知识库检索 (kb_retrieval, Top-8) │
        │  按角色构建 where 过滤条件           │
        └──────────────┬─────────────────────┘
                       ▼
              ┌── if_context（上下文命中判断）
              ▼                            ▼
  有上下文 ──► llm_answer ──► end_answer    无上下文 ──► llm_fallback ──► end_fallback
```

## 二、知识库构建

### 2.1 文档来源

`rag_kb/documents/` 存放 4 类制度文档（PDF/Markdown）：

| 文档类型 | 示例 | category 元数据 | 文档块数 |
|----------|------|----------------|----------|
| 人事制度 | 员工手册、考勤办法 | 人事制度 | 31 |
| 薪酬制度 | 工资管理办法 | 薪酬管理 | 25 |
| 财务制度 | 报销流程 | 财务报销 | 30 |
| 行政制度 | 办公管理办法 | 行政管理 | 38 |

当前知识库共 **124 个文档块**（可通过 ChromaDB 查询统计核对）。

### 2.2 文档预处理与分块

[preprocess.py](../rag_kb/scripts/preprocess.py) 负责 PDF/DOCX → 纯文本、去除页眉页脚、标题层级识别；[chunk_split.py](../rag_kb/scripts/chunk_split.py) 按 300-500 字符、10% 重叠分块。

每个 chunk 携带元数据（供权限过滤使用）：

```json
{
  "document_name": "人事制度-员工手册",
  "title_path": "第三章 休假制度 > 3.1 年假",
  "category": "人事制度",
  "department": "all"
}
```

### 2.3 向量索引

[embed_index.py](../rag_kb/scripts/embed_index.py) 与 [index_documents.py](../backend/scripts/index_documents.py) 使用 BAAI/bge-small-zh（本地缓存加载，`snapshot_download(local_files_only=True)`，规避 Docker 无外网问题）将每个 chunk 向量化写入 ChromaDB `company_kb` 集合。

## 三、Dify 工作流编排

### 3.1 工作流文件

| 文件 | 说明 |
|------|------|
| [company_kb_chatbot.dsl.json](../rag_kb/dify/company_kb_chatbot.dsl.json) | **唯一事实来源**，标准 Dify App DSL **v0.7.0**（顶层 `version: "0.7.0"`），可直接导入 Dify 平台 |
| [workflow.yaml](../rag_kb/dify/workflow.yaml) | 人类可读的设计说明（触发条件/节点/输出/错误处理/可扩展性） |
| [nodes/](../rag_kb/dify/nodes/) | 各节点的独立配置说明（YAML），与 DSL 逐一对齐 |

**导入方式**：Dify 控制台 → 创建应用 → 导入 DSL 文件。知识库依赖通过 `kb_retrieval` 节点的 `dataset_ids`（明文 UUID）引用；导入前请确认该 ID 为你在 Dify 中实际创建的知识库 ID。注意：DSL 顶层 `dependencies` 仅用于插件依赖（Github/Marketplace/Package），**不得**在其中声明数据集。

### 3.2 触发条件（开始节点输入）

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `query` | string | ✅ | 用户问题 |
| `user_id` | string | ✅ | 用户 ID（缺失则流程直接报错） |
| `role_code` | string | ✅ | boss / finance / employee |
| `department` | string | ❌ | 所属部门 |
| `history` | array | ❌ | 历史对话（用于指代消解） |

### 3.3 节点清单与数据流

```
start → llm_rewrite → code_parse → if_intent ─(greeting)→ llm_greeting → end_greeting
                                     └──(false)→ if_dataop ─(data_operation)→ tmp_dataop → end_dataop
                                                    └──(false)→ code_permission → kb_retrieval
                                                    → if_context ─(非空)→ llm_answer → end_answer
                                                                 └─(空)→ llm_fallback → end_fallback
```

| 节点 | 类型 | 职责 |
|------|------|------|
| llm_rewrite | LLM | 意图识别（greeting/policy/process/data_operation）+ 问题改写，输出 JSON 文本 |
| code_parse | 代码 | 容错解析 JSON（取首个 `{` 至末个 `}`），失败兜底 intent=policy |
| if_intent | if-else | greeting 分流 |
| if_dataop | if-else | data_operation 分流（两个 if-else 串联实现三路分支） |
| llm_greeting | LLM | 问候回复，主动提示可咨询领域 |
| tmp_dataop | 模板 | 数据操作提示：引导使用系统数据查询功能 |
| code_permission | 代码 | 按角色构建 ChromaDB where 过滤条件 |
| kb_retrieval | 知识检索 | Top-32 关键词检索，`score_threshold=0`（economy 索引，依赖 Dify 内置 TF-IDF 余弦重排） |
| if_context | if-else | 检索结果非空判断 |
| llm_answer | LLM | 基于上下文生成正式回答（注明来源） |
| llm_fallback | LLM | 兜底引导（按领域给出可咨询关键词） |
| end_* ×4 | 结束 | 统一输出 `answer` 变量 |

### 3.4 权限过滤矩阵（code_permission）

| 角色 | where 过滤条件 |
|------|---------------|
| boss | 无过滤（全量） |
| finance | `{"$or": [{"department": {"$in": ["财务部", "all"]}}, {"category": "财务报销"}]}` |
| employee | `{"category": {"$in": ["人事制度", "行政管理"]}}` |

### 3.5 输出规则（4 个结束分支）

| 分支 | 结束节点 | answer 来源 |
|------|----------|-------------|
| 问候 | end_greeting | llm_greeting.text |
| 数据操作 | end_dataop | tmp_dataop.output |
| 正式回答 | end_answer | llm_answer.text |
| 兜底引导 | end_fallback | llm_fallback.text |

## 四、答案生成约束

`llm_answer` / `llm_fallback` 的 system prompt 内置**应答红线**（消除"无法回答/转人工"体验）：

1. 参考资料不足时统一回复"该问题暂未收录到内部资料库"，并按领域给出可咨询关键词（人事/薪酬/财务/行政）
2. **禁止**使用"无法回答""无法答复""无法提供"等字眼
3. **禁止**使用"请咨询行政部""咨询行政部"等转人工话术
4. 仅基于参考资料作答、注明来源、不泄露敏感信息

## 五、错误处理机制

| 故障场景 | 处理方式 |
|----------|----------|
| LLM 输出非 JSON | code_parse 容错解析，失败兜底为 policy 意图，流程不中断 |
| 检索结果为空 / 全部弱相关 | if_context 未命中 → 走 llm_fallback 兜底引导分支 |
| LLM 调用失败 | Dify 自动重试 2 次；仍失败由上层/前端捕获提示 |
| 权限过滤异常 | code 节点返回 where_filter=None（等同于 Boss 全量），日志记录告警 |
| 必填输入缺失 | start 节点校验失败，返回错误信息 |

## 六、测试验证（模拟执行器）

由于 Dify 平台需手动导入，仓库提供 [workflow_simulator.py](../rag_kb/dify/simulator/workflow_simulator.py)，在容器内以真实组件（DeepSeek LLM + ChromaDB）逐节点模拟 DSL 图结构逻辑，验证分支路由与输出规则。

```bash
# 在 company-backend 容器内
docker cp workflow_simulator.py company-backend:/tmp/simulator/
docker exec company-backend python /tmp/simulator/workflow_simulator.py
```

**9 个测试用例全部通过**（9/9）：

| # | 场景 | 分支 | 结束节点 |
|---|------|------|----------|
| 1 | 制度咨询-年假 | rag | end_answer |
| 2 | 流程咨询-报销 | rag | end_answer |
| 3 | 制度咨询-加班费 | rag | end_answer |
| 4 | 问候-打招呼 | greeting | end_greeting |
| 5 | 数据操作-查工资 | data_operation | end_dataop |
| 6 | 弱相关-冷门问题 | rag | end_answer（LLM 正确引导） |
| 7 | 弱相关-无关问题 | rag | end_fallback（兜底引导） |
| 8 | 权限过滤-财务员工 | rag | end_answer |
| 9 | 错误处理-缺必填参数 | error | - |

**业务断言**：所有回答不得包含"无法回答""咨询行政部"字样。

检索阈值 `SCORE_THRESHOLD=0.25`（余弦距离）依据 124 块实测距离分布确定：相关查询 0.14~0.25、无关查询 0.25~0.30，两者在 0.25 处自然分离。该阈值仅用于**本地回退实现**的过滤；Dify 工作流内 `kb_retrieval` 已改为 `score_threshold=0`，依赖 TF-IDF 余弦重排排序而非硬过滤。

## 七、后端对接

后端采用 **Dify 工作流优先、本地 RAG 兜底** 的双模式实现：

- [rag_service.py](../backend/app/services/rag_service.py)：配置有效时优先调用 Dify `chat-messages` API（阻塞/流式均支持），从响应 `metadata.retriever_resources` 解析来源；Dify 不可用（网络不通/未启动）时自动回退本地 ChromaDB 检索 Top-8 + DeepSeek 生成
- Dify 开关：`.env` 中 `DIFY_API_KEY` 非空且非占位符即启用（`DIFY_BASE_URL` 默认 `http://host.docker.internal/v1`，经宿主 nginx 反代到 Dify API）
- [chat_service.py](../backend/app/services/chat_service.py)：路由决策为 RAG 时调用此服务
- 兜底话术**不含"请咨询行政部"**，以关键词引导替代转人工
- 前提：Dify 平台已导入 [company_kb_chatbot.dsl.json](../rag_kb/dify/company_kb_chatbot.dsl.json) 并**发布**应用、创建 API Key 填入 `.env`

## 八、可扩展性设计

| 扩展方向 | 实现方式 |
|----------|----------|
| 新增意图类型 | 增加一个 if-else 节点 + 对应处理分支，不影响主线 |
| 新增文档领域 | 更新 code_permission 权限矩阵 + 知识库 dataset |
| 开启 Rerank | 数据量增大后在 kb_retrieval 配置 reranking_model 与阈值 |
| 接入流式输出 | Dify chat 模式天然支持，无需改动工作流结构 |

## 九、环境要求

| 项目 | 要求 |
|------|------|
| Dify | langgenius/dify-community（Docker 部署，导入 DSL 使用） |
| ChromaDB | chromadb/chroma（Docker，端口 8000） |
| 嵌入模型 | BAAI/bge-small-zh（本地加载，约 100MB） |
| LLM | DeepSeek（云端 API，key 配置于环境变量） |
| Python 依赖 | 见 [rag_kb/requirements.txt](../rag_kb/requirements.txt) |
