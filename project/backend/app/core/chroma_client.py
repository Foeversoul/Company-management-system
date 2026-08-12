"""ChromaDB 向量数据库客户端

提供知识库集合管理与检索接口，支持元数据过滤。

注意：ChromaDB 的 HttpClient 是同步阻塞客户端，在 async 函数中调用其
query / get_or_create_collection 等方法会阻塞事件循环，因此统一通过
asyncio.to_thread 放入线程池执行。
"""
import asyncio
from typing import Any, Optional

import chromadb

from app.core.config import settings

# 持久化客户端（Docker 环境通过 HTTP 连接到 chromadb 服务）
_client: Optional[chromadb.HttpClient] = None


def get_chroma_client() -> chromadb.HttpClient:
    """获取 ChromaDB HTTP 客户端单例"""
    global _client
    if _client is None:
        _client = chromadb.HttpClient(
            host=settings.CHROMA_HOST,
            port=settings.CHROMA_PORT,
        )
    return _client


def get_collection(name: str = None):
    """获取或创建集合

    注意：不设置 embedding_function，嵌入由调用方自行生成。
    避免 ChromaDB 客户端下载默认英文 ONNX 模型。
    """
    client = get_chroma_client()
    return client.get_or_create_collection(
        name=name or settings.CHROMA_COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


async def query_knowledge(
    query_texts: list[str],
    n_results: int = 5,
    where: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """向量检索知识库

    自行生成 BAAI/bge-small-zh 向量进行查询，不依赖 ChromaDB 客户端的
    默认 ONNX 嵌入模型，避免 HuggingFace 慢速下载和英文模型中文检索质量差的问题。

    Args:
        query_texts: 查询文本列表
        n_results: 返回结果数
        where: 元数据过滤条件

    Returns:
        包含 documents/metadatas/distances 的检索结果
    """
    collection = get_collection()

    def _sync_query():
        model = _get_embedding_model()
        embeddings = model.encode(query_texts, show_progress_bar=False).tolist()
        return collection.query(
            query_embeddings=embeddings,
            n_results=n_results,
            where=where,
        )

    return await asyncio.to_thread(_sync_query)


# 嵌入模型单例
_embedding_model = None


def _get_embedding_model():
    """获取 BAAI/bge-small-zh 嵌入模型单例（延迟加载）

    通过 snapshot_download(local_files_only=True) 获取本地缓存路径后加载，
    避免 Docker 容器内无法访问 HuggingFace 导致超时。
    模型需预先通过 snapshot_download 下载到 /root/.cache/huggingface/。
    """
    global _embedding_model
    if _embedding_model is None:
        import os
        from huggingface_hub import snapshot_download
        from sentence_transformers import SentenceTransformer

        os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
        model_dir = snapshot_download(settings.EMBEDDING_MODEL, local_files_only=True)
        _embedding_model = SentenceTransformer(model_dir)
    return _embedding_model
