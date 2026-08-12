"""BGE-Rerank 重排序脚本

对向量检索 + BM25 检索的混合召回结果进行重排序，筛选 Top-3 最相关片段。
相似度阈值设为 0.7，低于阈值则触发无上下文兜底。
"""
from typing import Any

from loguru import logger

# 重排序相似度阈值
RELEVANCE_THRESHOLD = 0.7


def rerank(query: str, candidates: list[dict[str, Any]], top_k: int = 3) -> list[dict[str, Any]]:
    """使用 BGE-Rerank 对候选结果重排序

    Args:
        query: 用户查询
        candidates: 混合召回的候选结果（向量 Top5 + BM25 Top5）
        top_k: 返回的前 K 个结果

    Returns:
        重排序后的 Top-K 结果（相似度低于阈值的会被过滤）
    """
    try:
        from FlagEmbedding import FlagReranker

        # 加载重排序模型
        reranker = FlagReranker("BAAI/bge-reranker-base", use_fp16=True)

        # 构造 query-document 对
        pairs = [[query, c["content"]] for c in candidates]
        scores = reranker.compute_score(pairs, normalize=True)

        # 按分数排序
        scored_results = list(zip(candidates, scores))
        scored_results.sort(key=lambda x: x[1], reverse=True)

        # 过滤低于阈值的结果
        filtered = [
            {**c, "rerank_score": float(s)}
            for c, s in scored_results
            if s >= RELEVANCE_THRESHOLD
        ]

        if not filtered:
            logger.info("重排序后无结果超过阈值 {}，触发兜底", RELEVANCE_THRESHOLD)
            return []

        return filtered[:top_k]

    except ImportError:
        logger.warning("FlagEmbedding 未安装，返回原始候选结果")
        return candidates[:top_k]


def hybrid_retrieve(
    query: str,
    vector_results: list[dict],
    bm25_results: list[dict],
    top_k: int = 3,
) -> list[dict]:
    """混合召回 + 重排序

    Args:
        query: 用户查询
        vector_results: 向量检索 Top-5 结果
        bm25_results: BM25 检索 Top-5 结果
        top_k: 最终返回数量

    Returns:
        重排序后的 Top-K 结果
    """
    # 合并去重
    seen = set()
    candidates = []
    for result in vector_results + bm25_results:
        content = result.get("content", "")
        if content not in seen:
            seen.add(content)
            candidates.append(result)

    logger.info("混合召回合并去重后: {} 个候选", len(candidates))
    return rerank(query, candidates, top_k)


if __name__ == "__main__":
    # 测试重排序
    query = "年假怎么请"
    candidates = [
        {"content": "年假申请流程...", "metadata": {}},
        {"content": "考勤管理办法...", "metadata": {}},
    ]
    results = rerank(query, candidates)
    print(f"重排序结果: {results}")
