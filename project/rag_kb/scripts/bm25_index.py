"""BM25 关键词索引构建脚本

构建 BM25 关键词索引，与向量检索配合实现混合召回。
"""
import json
import pickle
from pathlib import Path

import jieba
from rank_bm25 import BM25Okapi
from loguru import logger


def tokenize_zh(text: str) -> list[str]:
    """中文分词（jieba）"""
    return list(jieba.cut(text))


def build_bm25_index(chunks_file: str, output_path: str = "./bm25_index.pkl") -> None:
    """构建 BM25 索引"""
    with open(chunks_file, "r", encoding="utf-8") as f:
        chunks = json.load(f)

    # 对所有文本块分词
    tokenized_corpus = [tokenize_zh(c["content"]) for c in chunks]
    bm25 = BM25Okapi(tokenized_corpus)

    # 保存索引与原始文档
    index_data = {
        "bm25": bm25,
        "documents": [c["content"] for c in chunks],
        "metadatas": [c["metadata"] for c in chunks],
    }
    with open(output_path, "wb") as f:
        pickle.dump(index_data, f)
    logger.info("BM25 索引构建完成，共 {} 篇文档", len(chunks))


def bm25_search(query: str, index_path: str = "./bm25_index.pkl", top_k: int = 5) -> list[dict]:
    """BM25 关键词检索"""
    with open(index_path, "rb") as f:
        index_data = pickle.load(f)

    bm25 = index_data["bm25"]
    tokenized_query = tokenize_zh(query)
    scores = bm25.get_scores(tokenized_query)

    # 取 Top-K
    top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
    results = []
    for idx in top_indices:
        results.append({
            "content": index_data["documents"][idx],
            "metadata": index_data["metadatas"][idx],
            "score": float(scores[idx]),
        })
    return results


if __name__ == "__main__":
    build_bm25_index("./chunks.json", "./bm25_index.pkl")
