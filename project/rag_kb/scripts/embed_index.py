"""向量化与入库脚本

使用 BAAI/bge-small-zh 嵌入模型将文本向量化，存入 ChromaDB。
每个 Chunk 附带元数据：文档名称、所属部门、生效日期、保密等级。
"""
import json
from pathlib import Path

from loguru import logger


def embed_and_index(chunks_file: str, collection_name: str = "company_kb") -> None:
    """向量化并写入 ChromaDB

    Args:
        chunks_file: 切片结果 JSON 文件
        collection_name: ChromaDB 集合名
    """
    import chromadb
    from sentence_transformers import SentenceTransformer

    # 加载嵌入模型（中文语义向量生成，维度 384）
    logger.info("加载嵌入模型 BAAI/bge-small-zh ...")
    model = SentenceTransformer("BAAI/bge-small-zh")

    # 加载切片数据
    with open(chunks_file, "r", encoding="utf-8") as f:
        chunks = json.load(f)
    logger.info("加载 {} 个文本块", len(chunks))

    # 连接 ChromaDB
    client = chromadb.HttpClient(host="localhost", port=8001)
    collection = client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )

    # 批量向量化与写入
    batch_size = 100
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i + batch_size]
        texts = [c["content"] for c in batch]
        metadatas = [c["metadata"] for c in batch]
        ids = [f"chunk_{i + j}" for j in range(len(batch))]

        # 向量化
        embeddings = model.encode(texts, show_progress_bar=False).tolist()

        # 写入 ChromaDB
        collection.add(
            ids=ids,
            documents=texts,
            metadatas=metadatas,
            embeddings=embeddings,
        )
        logger.info("写入批次 {}/{}", i // batch_size + 1, (len(chunks) - 1) // batch_size + 1)

    logger.info("向量化入库完成，共 {} 块", len(chunks))


if __name__ == "__main__":
    embed_and_index("./chunks.json", "company_kb")
