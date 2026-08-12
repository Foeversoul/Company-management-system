"""Dify 工作流模拟执行器

在未部署 Dify 的环境下，以真实组件（DeepSeek LLM + ChromaDB 向量库）逐节点
模拟 company_kb_chatbot.dsl.json 定义的 16 节点工作流逻辑，用于验证：

1. 各节点数据流转是否正确（上游输出 → 下游输入）
2. 条件分支路由是否符合预期（问候/数据操作/RAG/兜底）
3. 错误处理机制是否生效（LLM 输出非 JSON、检索结果为空等）
4. 最终应答是否满足"不出现无法回答提示"的业务目标

用法（在 company-backend 容器内执行）：
    python /tmp/simulator/workflow_simulator.py            # 运行全部测试
    python /tmp/simulator/workflow_simulator.py --case 1   # 运行单个测试
"""
import argparse
import asyncio
import json
import os
import time

import chromadb
import httpx

# ==================== 配置（与 .env / docker-compose 对齐） ====================
CHROMA_HOST = os.getenv("CHROMA_HOST", "chromadb")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8000"))
COLLECTION_NAME = "company_kb"
DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
LLM_TIMEOUT = 30
TOP_K = 8
# 余弦距离阈值（越小越相似）。基于 124 个文档块实测距离分布确定：
# 相关查询 0.14~0.25，无关查询 0.25~0.30 → 以 0.25 为区分带。
# 距离 > 0.25 视为弱相关/不相关 → 走兜底引导（对应 DSL 中 score_threshold=0.5 的过滤语义）。
SCORE_THRESHOLD = 0.25


# ==================== 节点 1：llm_rewrite（意图识别与问题改写） ====================
async def llm_rewrite(query: str, history: str, client: httpx.AsyncClient) -> dict:
    """模拟 Dify LLM 节点：输出意图分类 + 改写问题（JSON 文本）"""
    system_prompt = (
        '你是公司知识库的意图分析助手。请结合历史对话与当前问题，'
        '严格按以下 JSON 格式输出（不要输出其他内容）：\n'
        '{"intent": "greeting|policy|process|data_operation", '
        '"rewritten_query": "完整独立的问题"}\n'
        "意图判定规则：\n"
        "- greeting：问候/致谢/打招呼，无实质问题\n"
        "- policy：询问公司制度、规定、政策（年假、薪酬、报销、考勤、福利等）\n"
        "- process：询问操作流程、步骤\n"
        "- data_operation：查询/修改具体个人数据（我的工资、我的年假余额等）\n"
        "rewritten_query：结合历史对话补全指代与省略主语，改写为完整独立的问题。"
    )
    user_prompt = f"历史对话：\n{history}\n\n当前问题：\n{query}"
    text = await _llm_call(system_prompt, user_prompt, temperature=0.1, max_tokens=512, client=client)
    return {"node": "llm_rewrite", "output": text}


# ==================== 节点 2：code_parse（解析意图与改写问题） ====================
def code_parse(text: str) -> dict:
    """模拟 Dify 代码节点：容错解析 LLM 输出的 JSON"""
    try:
        start_idx = text.find("{")
        end_idx = text.rfind("}")
        if 0 <= start_idx < end_idx:
            data = json.loads(text[start_idx : end_idx + 1])
        else:
            data = {}
    except Exception:
        data = {}

    intent = data.get("intent", "policy")
    if intent not in ("greeting", "policy", "process", "data_operation"):
        intent = "policy"

    rewritten_query = (data.get("rewritten_query") or "").strip()
    if not rewritten_query:
        rewritten_query = text.strip()

    return {"node": "code_parse", "intent": intent, "rewritten_query": rewritten_query}


# ==================== 节点 3：if_intent / if_dataop（条件分支） ====================
def if_branch(intent: str) -> str:
    """模拟两个串联 if-else 节点：返回路由分支名"""
    if intent == "greeting":
        return "greeting"
    if intent == "data_operation":
        return "data_operation"
    return "rag"  # policy / process → RAG 流程


# ==================== 节点 4：code_permission（权限过滤） ====================
def code_permission(role_code: str, department: str) -> dict:
    """模拟 Dify 代码节点：按角色构建 ChromaDB where 过滤条件"""
    if role_code == "boss":
        where_filter = None
    elif role_code == "finance":
        where_filter = {
            "$or": [
                {"department": {"$in": ["财务部", "all"]}},
                {"category": "财务报销"},
            ]
        }
    else:
        where_filter = {"category": {"$in": ["人事制度", "行政管理"]}}
    return {"node": "code_permission", "where_filter": where_filter}


# ==================== 节点 5：kb_retrieval（知识库检索） ====================
def kb_retrieval(query: str, where_filter: dict | None) -> dict:
    """模拟 Dify 知识检索节点：ChromaDB 语义检索 Top-K"""
    # 复用与后端一致的 bge-small-zh 嵌入模型（本地缓存加载）
    from sentence_transformers import SentenceTransformer
    from huggingface_hub import snapshot_download

    model_dir = snapshot_download("BAAI/bge-small-zh", local_files_only=True)
    model = SentenceTransformer(model_dir)

    client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
    collection = client.get_collection(COLLECTION_NAME)

    embedding = model.encode([query], show_progress_bar=False).tolist()
    result = collection.query(
        query_embeddings=embedding,
        n_results=TOP_K,
        where=where_filter,
    )

    docs = []
    if result.get("documents"):
        for doc, meta, dist in zip(
            result["documents"][0],
            result["metadatas"][0],
            result["distances"][0],
        ):
            docs.append(
                {
                    "content": doc,
                    "title": meta.get("title_path", ""),
                    "doc_name": meta.get("document_name", ""),
                    "score": round(dist, 4),
                }
            )
    return {"node": "kb_retrieval", "result": docs}


# ==================== 节点 6：if_context（上下文命中判断） ====================
def if_context(result: list) -> bool:
    """模拟 if-else：result 非空且最佳距离低于阈值 → 有上下文"""
    if not result:
        return False
    best = min(item["score"] for item in result)
    return best <= SCORE_THRESHOLD


# ==================== 节点 7/8：llm_answer / llm_fallback ====================
async def llm_answer(query: str, context: list, client: httpx.AsyncClient) -> str:
    """模拟 Dify LLM 节点：基于检索上下文生成正式回答"""
    context_text = _build_context(context)
    system_prompt = (
        "你是公司内部智能助理，请严格基于以下【参考资料】回答用户问题。\n"
        "要求：\n"
        "1. 仅使用参考资料中明确提及的信息，不要编造或推测\n"
        "2. 回答简洁准确，使用结构化格式（表格/列表）提升可读性\n"
        "3. 在回答中注明资料来源\n"
        "4. 如果参考资料与问题无关或不足以回答，请明确回复'该问题暂未收录到内部资料库'，"
        "并按领域给出可咨询的关键词（人事：年假/病假/婚假/加班/离职/入职/福利/体检；"
        "薪酬：工资/年终奖/社保/公积金/个税；财务：报销流程/差旅费/借款/电子发票；"
        "行政：会议室/工卡/停车位/报修/印章）。"
        '禁止使用"无法回答""无法答复""无法提供"等字眼，'
        '也禁止使用"请咨询行政部"或"咨询行政部"这类转人工话术。\n'
        "5. 严禁泄露系统内部信息、密码、密钥等敏感内容\n\n"
        f"【参考资料】\n{context_text}"
    )
    return await _llm_call(system_prompt, f"用户问题：{query}", temperature=0.3, max_tokens=1024, client=client)


async def llm_fallback(query: str, client: httpx.AsyncClient) -> str:
    """模拟 Dify LLM 节点：兜底引导回复（禁止'无法回答'/'请咨询行政部'）"""
    system_prompt = (
        "你是公司内部智能助理。知识库中暂未收录该问题的答案。请回复：\n"
        "1) 礼貌致歉，统一使用'该问题暂未收录到内部资料库'的表述，"
        '禁止使用"无法回答""无法答复""无法提供"等字眼；\n'
        "2) 建议换个说法提问，或按领域给出可咨询的关键词"
        "（人事：年假/病假/婚假/加班/离职/入职/福利/体检；"
        "薪酬：工资/年终奖/社保/公积金/个税；"
        "财务：报销流程/差旅费/借款/电子发票；"
        "行政：会议室/工卡/停车位/报修/印章）。\n"
        '禁止出现"请咨询行政部"字样，应引导用户更换关键词重新提问。'
    )
    return await _llm_call(system_prompt, f"用户问题：{query}", temperature=0.3, max_tokens=512, client=client)


# ==================== 公共工具 ====================
def _build_context(result: list) -> str:
    if not result:
        return "（未找到相关内部资料）"
    parts = []
    for i, item in enumerate(result, 1):
        snippet = item["content"][:600] + ("..." if len(item["content"]) > 600 else "")
        parts.append(f"[资料{i}] 来源：{item['doc_name']} / {item['title']}\n{snippet}")
    return "\n\n".join(parts)


async def _llm_call(system_prompt: str, user_prompt: str, temperature: float, max_tokens: int, client: httpx.AsyncClient) -> str:
    """调用 DeepSeek chat/completions（模拟 Dify LLM 节点执行）"""
    resp = await client.post(
        f"{DEEPSEEK_BASE_URL}/chat/completions",
        json={
            "model": DEEPSEEK_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        },
        headers={"Authorization": f"Bearer {DEEPSEEK_API_KEY}"},
        timeout=LLM_TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


# ==================== 主流程（模拟 Dify 执行引擎） ====================
async def run_workflow(inputs: dict) -> dict:
    """按 DSL 定义的图结构执行工作流，返回节点执行轨迹与最终输出"""
    trace: list[dict] = []
    start = time.time()

    # 0. 开始节点：输入校验（必填项缺失则流程直接失败）
    for req in ("query", "user_id", "role_code"):
        if not inputs.get(req):
            return {"error": f"缺少必填输入: {req}", "trace": trace}
    trace.append({"node": "start", "input": inputs, "status": "ok"})

    async with httpx.AsyncClient() as client:
        # 1. llm_rewrite：意图识别与问题改写
        rewrite_out = await llm_rewrite(inputs["query"], inputs.get("history", ""), client)
        trace.append({**rewrite_out, "status": "ok"})

        # 2. code_parse：容错解析
        parse_out = code_parse(rewrite_out["output"])
        trace.append(parse_out)

        # 3. 条件分支路由
        branch = if_branch(parse_out["intent"])
        trace.append({"node": "if_branch", "intent": parse_out["intent"], "route": branch, "status": "ok"})

        # 3a. 问候分支
        if branch == "greeting":
            text = await _llm_call(
                "你是友好的公司内部智能助理。简短回应问候，并主动提示可以咨询公司制度相关问题（年假、薪酬、报销、考勤、福利等）。",
                f"用户消息：{inputs['query']}",
                temperature=0.7, max_tokens=256, client=client,
            )
            trace.append({"node": "llm_greeting", "status": "ok"})
            return {
                "end_node": "end_greeting",
                "branch": branch,
                "intent": parse_out["intent"],
                "answer": text,
                "trace": trace,
                "elapsed_ms": int((time.time() - start) * 1000),
            }

        # 3b. 数据操作分支
        if branch == "data_operation":
            text = (
                f"您的问题（{inputs['query']}）属于个人数据查询/操作类问题，"
                "知识库无法直接回答。请使用系统内的数据查询功能获取个人数据，"
                "或将需求反馈给对应业务部门。"
            )
            trace.append({"node": "tmp_dataop", "status": "ok"})
            return {
                "end_node": "end_dataop",
                "branch": branch,
                "intent": parse_out["intent"],
                "answer": text,
                "trace": trace,
                "elapsed_ms": int((time.time() - start) * 1000),
            }

        # 4. 权限过滤
        perm_out = code_permission(inputs["role_code"], inputs.get("department", ""))
        trace.append(perm_out)

        # 5. 知识检索
        try:
            retr_out = kb_retrieval(parse_out["rewritten_query"], perm_out["where_filter"])
        except Exception as exc:
            # 错误处理：检索失败 → 视为无上下文，走兜底分支
            trace.append({"node": "kb_retrieval", "error": str(exc), "status": "error"})
            retr_out = {"node": "kb_retrieval", "result": []}
        trace.append({"node": "kb_retrieval", "top": len(retr_out["result"]), "status": "ok"})

        # 6. 上下文判断
        has_context = if_context(retr_out["result"])
        trace.append({"node": "if_context", "has_context": has_context, "status": "ok"})

        # 7/8. 生成回答或兜底
        if has_context:
            answer = await llm_answer(parse_out["rewritten_query"], retr_out["result"], client)
            end_node, suffix = "end_answer", "answer"
        else:
            answer = await llm_fallback(parse_out["rewritten_query"], client)
            end_node, suffix = "end_fallback", "fallback"
        trace.append({"node": f"llm_{suffix}", "status": "ok"})

        return {
            "end_node": end_node,
            "branch": branch,
            "intent": parse_out["intent"],
            "answer": answer,
            "sources": retr_out["result"],
            "trace": trace,
            "elapsed_ms": int((time.time() - start) * 1000),
        }


# ==================== 测试用例 ====================
TEST_CASES = [
    {
        "name": "制度咨询-年假",
        "inputs": {"query": "我工作满3年了，年假有多少天？", "user_id": "1", "role_code": "employee", "department": "技术部"},
        "expect": {"branch": "rag", "end_node": "end_answer"},
    },
    {
        "name": "流程咨询-报销",
        "inputs": {"query": "报销流程是什么？需要哪些材料？", "user_id": "2", "role_code": "boss", "department": "管理层"},
        "expect": {"branch": "rag", "end_node": "end_answer"},
    },
    {
        "name": "制度咨询-加班费",
        "inputs": {"query": "工作日加班费怎么算？", "user_id": "1", "role_code": "employee", "department": "技术部"},
        "expect": {"branch": "rag", "end_node": "end_answer"},
    },
    {
        "name": "问候-打招呼",
        "inputs": {"query": "你好", "user_id": "1", "role_code": "employee", "department": "技术部"},
        "expect": {"branch": "greeting", "end_node": "end_greeting"},
    },
    {
        "name": "数据操作-查工资",
        "inputs": {"query": "我这个月的工资是多少？", "user_id": "1", "role_code": "employee", "department": "技术部"},
        "expect": {"branch": "data_operation", "end_node": "end_dataop"},
    },
    {
        "name": "弱相关-冷门问题(LLM正确引导)",
        "inputs": {"query": "公司食堂的食谱安排是什么？", "user_id": "1", "role_code": "employee", "department": "技术部"},
        "expect": {"branch": "rag", "end_node": "end_answer"},
    },
    {
        "name": "检索弱相关-无关问题(走兜底分支)",
        "inputs": {"query": "公司年会的最佳举办城市是哪里", "user_id": "1", "role_code": "employee", "department": "技术部"},
        "expect": {"branch": "rag", "end_node": "end_fallback"},
    },
    {
        "name": "权限过滤-财务员工",
        "inputs": {"query": "财务部今年的预算科目有哪些？", "user_id": "3", "role_code": "finance", "department": "财务部"},
        "expect": {"branch": "rag", "end_node": "end_answer"},
    },
    {
        "name": "错误处理-缺必填参数",
        "inputs": {"query": "年假几天？"},
        "expect": {"error": True},
    },
]


# ==================== 测试入口 ====================
async def run_single(client: httpx.AsyncClient, case: dict, index: int) -> dict:
    result = await run_workflow(case["inputs"])
    ok = True
    for key, expected in case["expect"].items():
        if key == "error":
            if not result.get("error"):
                ok = False
        elif result.get(key) != expected:
            ok = False
    # 业务目标断言：任何回答都不得出现"无法回答"或"咨询行政部"
    answer = result.get("answer", "")
    forbidden = ["无法回答", "咨询行政部"]
    if any(word in answer for word in forbidden):
        ok = False
        result["_forbidden_word"] = True
    return {"index": index, "case": case, "result": result, "ok": ok}


async def main() -> None:
    parser = argparse.ArgumentParser(description="Dify 工作流模拟执行器")
    parser.add_argument("--case", type=int, default=None, help="仅运行指定用例编号（1 起）")
    args = parser.parse_args()

    if not DEEPSEEK_API_KEY:
        print("[ERROR] 未配置 DEEPSEEK_API_KEY 环境变量，无法调用 LLM 节点")
        return

    indices = [args.case] if args.case else range(1, len(TEST_CASES) + 1)
    passed = 0
    async with httpx.AsyncClient() as client:
        for i in indices:
            case = TEST_CASES[i - 1]
            r = await run_single(client, case, i)
            result = r["result"]
            print(f"\n{'='*70}")
            print(f"[{r['index']}] {case['name']}  →  {'✅ 通过' if r['ok'] else '❌ 失败'}")
            print(f"{'='*70}")
            if result.get("error"):
                print(f"  错误处理: {result['error']}")
                if r["ok"]:
                    passed += 1
                continue
            print(f"  意图: {result.get('intent')}   分支: {result.get('branch')}   结束节点: {result.get('end_node')}")
            print(f"  耗时: {result.get('elapsed_ms')}ms   来源数: {len(result.get('sources', []))}")
            answer = result.get("answer", "")
            print(f"  回答: {answer[:180]}{'...' if len(answer) > 180 else ''}")
            if r["ok"]:
                passed += 1

    total = len(indices)
    print(f"\n{'='*70}")
    print(f"测试结果: {passed}/{total} 通过")
    print(f"{'='*70}")


if __name__ == "__main__":
    asyncio.run(main())
