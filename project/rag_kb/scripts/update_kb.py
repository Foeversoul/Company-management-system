"""知识库增量更新脚本

新增/修订制度时，仅重新处理变更文档，不重建全库。
"""
import argparse
from pathlib import Path

from loguru import logger


def incremental_update(doc_path: str, collection_name: str = "company_kb") -> None:
    """增量更新单个文档

    Args:
        doc_path: 变更文档路径
        collection_name: ChromaDB 集合名
    """
    import chromadb

    doc_file = Path(doc_path)
    logger.info("增量更新文档: {}", doc_file.name)

    # 1. 删除该文档的旧向量
    client = chromadb.HttpClient(host="localhost", port=8001)
    collection = client.get_or_create_collection(name=collection_name)

    # 按 metadata.document_name 删除旧记录
    collection.delete(where={"document_name": doc_file.stem})
    logger.info("已删除 {} 的旧向量", doc_file.stem)

    # 2. 重新清洗、切片、向量化（复用其他脚本逻辑）
    # TODO: 调用 preprocess.py + chunk_split.py + embed_index.py
    logger.info("请依次执行 preprocess.py → chunk_split.py → embed_index.py 完成更新")


def mark_expired(doc_name: str, collection_name: str = "company_kb") -> None:
    """标记过期制度为失效（检索时默认过滤）"""
    import chromadb

    client = chromadb.HttpClient(host="localhost", port=8001)
    collection = client.get_or_create_collection(name=collection_name)
    collection.update(
        where={"document_name": doc_name},
        metadatas=[{"status": "expired"}],
    )
    logger.info("已标记 {} 为失效", doc_name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--doc", help="变更文档路径")
    parser.add_argument("--expire", help="标记失效的文档名")
    args = parser.parse_args()
    if args.expire:
        mark_expired(args.expire)
    elif args.doc:
        incremental_update(args.doc)
