# RAG 知识库模块

基于 **Dify 工作流编排** + **ChromaDB 向量库** + **BGE 嵌入与重排序**，
构建可管控、可更新的内部知识问答能力，确保 AI 回答基于内部制度、不编造信息。

## 目录结构

```
rag_kb/
├── documents/                 # 原始知识文档（PDF/Word）
│   ├── employee_handbook.pdf  # 员工手册
│   ├── finance_policy.pdf     # 财务报销制度
│   ├── attendance_rule.pdf    # 考勤管理办法
│   └── salary_system.pdf      # 薪酬管理制度
├── scripts/                   # 知识库处理脚本
│   ├── preprocess.py          # 文档清洗（去页眉页脚水印）
│   ├── chunk_split.py         # 语义切片（300-500字符，10%重叠）
│   ├── embed_index.py         # bge-small-zh 向量化入库
│   ├── update_kb.py           # 增量更新知识库
│   ├── bm25_index.py          # BM25 关键词索引
│   └── rerank.py              # BGE-Rerank 重排序
├── dify/                      # Dify 工作流配置
│   ├── workflow.yaml          # 完整工作流定义
│   ├── nodes/                 # 4 节点配置
│   └── README.md              # Dify 部署指南
├── chroma_db/                 # ChromaDB 持久化数据（gitignore）
└── requirements.txt
```

## 快速开始

### 1. 安装依赖
```powershell
pip install -r requirements.txt
```

### 2. 放置知识文档
将公司制度文档（PDF/Word）放入 `documents/` 目录。

### 3. 构建知识库
```powershell
# 步骤1：文档清洗
python scripts/preprocess.py

# 步骤2：语义切片
python scripts/chunk_split.py

# 步骤3：向量化入库（需先启动 ChromaDB）
python scripts/embed_index.py

# 步骤4：构建 BM25 索引
python scripts/bm25_index.py
```

### 4. 配置 Dify 工作流
参考 `dify/README.md` 在 Dify 平台配置 4 节点工作流。

## 切片策略

- **切片方式**：语义切片（按标题层级 + 语义完整性）
- **块长度**：300-500 字符
- **重叠比例**：10%（避免语义断裂）
- **元数据**：文档名称、所属部门、生效日期、保密等级

## 混合检索

```
用户查询
  ├─ 向量检索（bge-small-zh）→ Top 5
  ├─ BM25 关键词检索（jieba 分词）→ Top 5
  └─ 合并去重 → BGE-Rerank 重排序 → Top 3（阈值 0.7）
```

## 更新机制

- **增量更新**：新增/修订制度时仅处理变更文档（`update_kb.py`）
- **版本管理**：保留历史版本文档，支持按生效时间检索
- **下线机制**：过期制度标记 `status=expired`，检索时默认过滤
