# Dify RAG 工作流部署指南

> **DSL 版本规范：0.7.0**
> 本项目所有 Dify 开发、配置与实现统一使用 DSL v0.7.0 规范（顶层结构：
> `kind` / `version` / `app` / `dependencies`）。开发、测试、部署全流程均以该版本为准，
> 任何 DSL 变更不得偏离 0.7.0 的语法与字段约束。
> 本指南说明如何在 Dify 平台运行 [company_kb_chatbot.dsl.json](./company_kb_chatbot.dsl.json) 定义的 16 节点 RAG 工作流。
> 唯一事实来源为 DSL 文件；[workflow.yaml](./workflow.yaml) 为设计说明，[nodes/](./nodes/) 为节点配置说明。

## 工作流概述

| 流程 | 说明 |
|------|------|
| 意图识别 | llm_rewrite 输出 JSON（greeting/policy/process/data_operation） |
| 三路分支 | 问候 / 数据操作 / RAG 主线（if_intent + if_dataop 串联） |
| 权限过滤 | code_permission 按角色构建 ChromaDB where 条件 |
| 知识检索 | kb_retrieval Top-32，score_threshold=0（economy 关键词索引） |
| 回答/兜底 | if_context 命中走 llm_answer，未命中走 llm_fallback（无"无法回答"字样） |

## 部署步骤

### 1. 部署 Dify 平台

> ⚠️ 项目 [docker-compose.yml](../../docker-compose.yml) **不包含** Dify 服务（原单容器骨架
> 已于 A4 清理，Dify 独立部署，不受 Compose 管理）。请按 Dify 官方方式部署完整版：

```bash
# 拉取 Dify 官方仓库（需 Docker 环境）
git clone https://github.com/langgenius/dify.git
cd dify/docker
cp .env.example .env
docker compose up -d
# 访问 http://localhost，完成管理员初始化
```

> **本机实际部署**：Dify 1.16.0 部署于 `D:\dify\docker`（独立 Compose，14 容器，经宿主 80 nginx 反代）。
> 管理员账号 `3507972552@qq.com`；控制台 `http://localhost`，Service API `http://localhost/v1`。

### 2. 配置模型供应商（Dify 1.16 插件架构）

> **Dify ≥ 1.10 已改为插件架构**：模型供应商不再是内置项，必须先安装对应**插件**，
> 旧版"设置 → 模型供应商 → DeepSeek"直接填 Key 的方式已失效。安装步骤：

```bash
# 2.1 从 marketplace 拉取 deepseek 插件 .difypkg（注意需完整哈希标识符，否则报
#     "plugin unique identifier is invalid"）
curl -sS -o deepseek.difypkg \
  "https://marketplace.dify.ai/api/v1/plugins/download?unique_identifier=langgenius%2Fdeepseek%3A0.0.19%401aa3c64e2f50179afe8410ad79412dab92bf5919a27da8e2b13071b5e5f8ce81"

# 2.2 登录 Dify 控制台 API 后上传并安装插件
curl -X POST http://localhost/console/api/workspaces/current/plugin/upload/pkg \
  -H "Cookie: access_token=$TOKEN; csrf_token=$CSRF" -H "X-CSRF-Token: $CSRF" \
  -F "pkg=@deepseek.difypkg"
curl -X POST http://localhost/console/api/workspaces/current/plugin/install/pkg \
  -H "X-CSRF-Token: $CSRF" -H "Content-Type: application/json" \
  -d '{"plugin_unique_identifiers":["langgenius/deepseek:0.0.19@1aa3c64e2f50179afe8410ad79412dab92bf5919a27da8e2b13071b5e5f8ce81"]}'
# 日志出现 "Installed model: deepseek" / "local runtime ready" 即安装成功

# 2.3 为 DeepSeek 供应商配置 API Key 凭据（缺少凭据时调用工作流会报 "Model is not configured"）
curl -X POST http://localhost/console/api/workspaces/current/model-providers/deepseek/credentials \
  -H "Cookie: access_token=$TOKEN; csrf_token=$CSRF" -H "X-CSRF-Token: $CSRF" \
  -H "Content-Type: application/json" -d '{"credentials":{"api_key":"sk-xxx"}}'
```

| 用途 | 供应商 | 说明 |
|------|--------|------|
| 对话模型（LLM） | DeepSeek 插件 | 安装 `langgenius/deepseek:0.0.19` 后配置 `api_key` 凭据；DSL 中 llm 节点均使用 `deepseek-chat` |
| 嵌入模型（Embedding） | — | 本库使用 economy（关键词）索引，无需 embedding 模型 |

### 3. 创建知识库并获取 dataset ID

1. 顶部导航 → **知识库** → **创建知识库** → 命名如 `company_kb`
2. 上传 `../../rag_kb/documents/` 下的制度文档（人事/薪酬/财务/行政）
3. 分块策略建议 300-500 字符、10% 重叠；嵌入模型选择步骤 2 配置的 bge-small-zh
4. 创建并完成索引后，**浏览器地址栏 URL** 形如：
   ```
   http://localhost/datasets/xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx/documents
   ```
   中间那段 UUID（`xxxxxxxx-...`）即为 **dataset ID**。

也可通过 API 获取：

```bash
curl -H "Authorization: Bearer <个人access_token>" http://localhost/v1/datasets
# 返回 JSON 中每个元素的 "id" 即为 dataset ID
```

### 4. 替换 DSL 中的占位符

编辑 [company_kb_chatbot.dsl.json](./company_kb_chatbot.dsl.json)，定位 `kb_retrieval` 节点（约第 291 行）：

```json
"dataset_ids": [
  "REPLACE_WITH_YOUR_DATASET_ID"
]
```

将 `"REPLACE_WITH_YOUR_DATASET_ID"` 替换为第 3 步获取的真实 UUID，并保持 JSON 合法（逗号/引号不变）。

### 5. 导入工作流 DSL

1. Dify 控制台 → **工作室** → 创建应用 → 选择**从 DSL 文件导入**
2. 选择修改后的 `company_kb_chatbot.dsl.json`
3. 打开工作流画布核对：16 节点 / 4 个结束分支、`kb_retrieval` 已关联正确知识库
4. 右上角**调试运行**：输入 query / user_id / role_code / department / history 验证各分支

### 6. 发布并接入后端

1. 调试通过后点击**发布**
2. 应用 → **API 访问** → 创建 API Key（形如 `app-xxxxxxxx`）
3. 填入后端 [.env](../../deploy/.env.example)：

```
DIFY_BASE_URL=http://host.docker.internal/v1
DIFY_API_KEY=app-xxxxxxxx
```

> **本机实际值**：知识库 `a28962a9-2631-468d-b5cf-ae24bba12610`（economy 索引，4 份制度文档），
> 应用 `8e41a8a4-9f8b-4701-819e-4ed4dd84ae4f`（advanced-chat，工作流已发布），
> API Key `app-VuGKOAOYd1cMmrO9RTBpVmDW`（同步于 [.env](../../.env) 的 `DIFY_API_KEY`）。

后端 [config.py](../../backend/app/core/config.py) 已配置 Dify；[rag_service.py](../../backend/app/services/rag_service.py)
的 `_dify_chat` / `_dify_chat_stream` 即调用 Dify 工作流 API（advanced-chat `/chat-messages`），失败自动回退本地 RAG。

## 节点配置文件

| 节点 | 文件 | 说明 |
|------|------|------|
| llm_rewrite | [01_llm_rewrite.yaml](./nodes/01_llm_rewrite.yaml) | 意图识别 + 问题改写 |
| code_parse | [02_code_parse.yaml](./nodes/02_code_parse.yaml) | JSON 容错解析 |
| if_intent / if_dataop | [03_if_intent.yaml](./nodes/03_if_intent.yaml) | 三路分支判断 |
| code_permission | [04_code_permission.yaml](./nodes/04_code_permission.yaml) | 权限过滤矩阵 |
| kb_retrieval | [05_kb_retrieval.yaml](./nodes/05_kb_retrieval.yaml) | Top-32 检索（economy 索引） |
| if_context | [06_if_context.yaml](./nodes/06_if_context.yaml) | 上下文命中判断 |
| llm_answer | [07_llm_answer.yaml](./nodes/07_llm_answer.yaml) | 生成回答 |
| llm_fallback | [08_llm_fallback.yaml](./nodes/08_llm_fallback.yaml) | 兜底引导 |

## 验证

导入前可先运行模拟执行器验证工作流逻辑（9/9 用例）：

```bash
docker cp simulator/workflow_simulator.py company-backend:/tmp/simulator/
docker exec company-backend python /tmp/simulator/workflow_simulator.py
```

## 运维须知：economy 关键词索引与 jieba 自定义词典

**背景**：知识库使用 economy（关键词）索引。Dify 用 jieba TF-IDF 提取关键词，
默认词典会把"年假"等复合词切成"年/假"，导致：
1. 索引阶段关键词表缺失"年假"，相关片段无法被召回；
2. 查询阶段命中高频泛词（如"公司"），Top-K 被无关片段挤占；
3. `score_threshold` 若按语义向量的 0.5 配置，economy 的 TF-IDF 余弦分数
   量纲不同，会误杀全部命中片段。

**修复已落地**（对应 [jieba_dict.txt](./jieba_dict.txt)）：

| 项 | 值 | 说明 |
|----|-----|------|
| jieba 自定义词典 | [jieba_dict.txt](./jieba_dict.txt) | 追加公司制度词汇（年假/调休/报销/公积金等 70+ 词） |
| kb_retrieval top_k | 32 | economy 粗排后由 TF-IDF 余弦重排，确保相关片段进 Top-32 |
| kb_retrieval score_threshold | 0 | 兼容 economy 分数量纲，避免误杀 |
| 关键词索引 | 已重建 | `dataset_keyword_tables` 重新生成，含"年假"等词 |

**容器重建后的恢复步骤**（dict.txt 位于镜像内，`docker compose up -d --force-recreate`
或删除容器后需重新执行）：

```bash
# 1. 将词典追加到 api / worker / worker_beat 三个容器（注释行会被跳过）
for c in docker-api-1 docker-worker-1 docker-worker_beat-1; do
  docker cp "project/rag_kb/dify/jieba_dict.txt" $c:/tmp/jieba_dict.txt
  docker exec $c sh -c \
    "grep -v '^#' /tmp/jieba_dict.txt >> /app/api/.venv/lib/python3.12/site-packages/jieba/dict.txt && rm -f /tmp/jieba.cache"
done

# 2. 重启三个容器，使运行中的进程加载新词典
docker restart docker-api-1 docker-worker-1 docker-worker_beat-1

# 3. 重建关键词索引（脚本需在 api 容器内运行，DATASET_ID 换成实际值）
#    docker cp 以下逻辑到 /tmp/rebuild_kw_index.py 后执行：
#    keyword.delete(session) -> 读取 document_segments -> keyword.add_texts(...) -> commit
```

> 提示：若后续知识库升级为 high_quality（向量）索引，则 top_k 可回调至 8、
> score_threshold 可恢复语义阈值（如 0.5），并需配置 embedding 模型。

