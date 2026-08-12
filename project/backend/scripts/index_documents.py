"""知识库文档一键索引脚本

读取 rag_kb/documents/ 下的 Markdown 文档，按标题层级切片，
使用 BAAI/bge-small-zh 向量化后写入 ChromaDB。

用法: python index_documents.py [--host chromadb] [--port 8000] [--collection company_kb]
"""
import argparse
import re
import time
import uuid
from pathlib import Path

from loguru import logger


# 切片参数
CHUNK_MIN_SIZE = 200  # 最小块字符数（低于此不单独成块，合并到上一块）
CHUNK_MAX_SIZE = 800  # 最大块字符数


def parse_markdown_sections(text: str, doc_name: str) -> list[dict]:
    """按 Markdown 标题层级（## / ###）切分文档为段落块

    每个块附带标题路径（如"第三章 休假制度 > 3.1 年假"）作为元数据，
    提升检索时的语义相关性。
    """
    lines = text.split("\n")
    sections: list[dict] = []
    current_title = ""
    current_subtitle = ""
    current_lines: list[str] = []

    def flush_section():
        nonlocal current_lines
        content = "\n".join(current_lines).strip()
        if not content:
            current_lines = []
            return
        # 过长段落按自然段落二次切分
        chunks = _split_long_text(content)
        for chunk in chunks:
            sections.append({
                "content": chunk,
                "title": f"{current_title} > {current_subtitle}".strip(" >"),
                "doc_name": doc_name,
            })
        current_lines = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("## ") and not stripped.startswith("### "):
            flush_section()
            current_title = stripped[3:].strip()
            current_subtitle = ""
        elif stripped.startswith("### "):
            flush_section()
            current_subtitle = stripped[4:].strip()
        elif stripped.startswith("# ") and not stripped.startswith("## "):
            # 文档一级标题（如"# 员工手册"），跳过
            continue
        elif stripped == "---":
            # 分隔线，刷新段落
            flush_section()
        elif stripped:
            current_lines.append(line)

    # 最后一节
    flush_section()
    return sections


def _split_long_text(text: str) -> list[str]:
    """将过长文本按段落边界二次切分"""
    if len(text) <= CHUNK_MAX_SIZE:
        return [text]

    chunks = []
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    current = ""

    for para in paragraphs:
        if len(current) + len(para) + 1 > CHUNK_MAX_SIZE and len(current) >= CHUNK_MIN_SIZE:
            chunks.append(current)
            current = para
        else:
            current = (current + "\n\n" + para).strip() if current else para

    if current:
        # 如果最后一段太短，合并到前一段
        if len(current) < CHUNK_MIN_SIZE and chunks:
            chunks[-1] = chunks[-1] + "\n\n" + current
        else:
            chunks.append(current)

    return chunks


def build_doc_metadata(doc_name: str) -> dict:
    """根据文档名推断元数据"""
    meta = {
        "人事": {"department": "人力资源部", "category": "人事制度"},
        "薪酬": {"department": "人力资源部", "category": "薪酬管理"},
        "财务": {"department": "财务部", "category": "财务报销"},
        "行政": {"department": "行政部", "category": "行政管理"},
    }
    for key, val in meta.items():
        if key in doc_name:
            return val
    return {"department": "all", "category": "通用"}


def index_documents(
    docs_dir: str,
    chroma_host: str = "chromadb",
    chroma_port: int = 8000,
    collection_name: str = "company_kb",
) -> None:
    """主流程：读取文档 → 切片 → 向量化 → 写入 ChromaDB"""
    import chromadb
    from sentence_transformers import SentenceTransformer

    docs_path = Path(docs_dir)
    if not docs_path.exists():
        logger.error("文档目录不存在: {}", docs_path)
        return

    # 1. 读取并切分所有 Markdown 文档
    all_sections: list[dict] = []
    for md_file in sorted(docs_path.glob("*.md")):
        logger.info("处理文档: {}", md_file.name)
        text = md_file.read_text(encoding="utf-8")
        sections = parse_markdown_sections(text, md_file.stem)
        all_sections.extend(sections)
        logger.info("  {} → {} 个文本块", md_file.name, len(sections))

    logger.info("总计 {} 个文本块待入库", len(all_sections))

    # 2. 加载嵌入模型（通过本地缓存路径，避免 Docker 内无法访问 HuggingFace）
    import os
    from huggingface_hub import snapshot_download

    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    model_dir = snapshot_download("BAAI/bge-small-zh", local_files_only=True)
    logger.info("加载嵌入模型: {}", model_dir)
    model = SentenceTransformer(model_dir)

    # 3. 连接 ChromaDB，清空旧数据
    logger.info("连接 ChromaDB ({}:{})", chroma_host, chroma_port)
    client = chromadb.HttpClient(host=chroma_host, port=chroma_port)

    # 删除旧集合，重新创建
    try:
        client.delete_collection(name=collection_name)
        logger.info("已删除旧集合: {}", collection_name)
    except Exception:
        pass

    collection = client.create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )

    # 4. 批量向量化与写入
    batch_size = 50
    for i in range(0, len(all_sections), batch_size):
        batch = all_sections[i : i + batch_size]
        texts = [s["content"] for s in batch]
        metadatas = [
            {
                **build_doc_metadata(s["doc_name"]),
                "document_name": s["doc_name"],
                "title_path": s["title"],
            }
            for s in batch
        ]
        ids = [str(uuid.uuid4()) for _ in batch]

        start = time.time()
        embeddings = model.encode(texts, show_progress_bar=False).tolist()

        collection.add(
            ids=ids,
            documents=texts,
            metadatas=metadatas,
            embeddings=embeddings,
        )
        elapsed = (time.time() - start) * 1000
        logger.info(
            "批次 {}/{}: {} 块完成, 耗时 {:.0f}ms",
            i // batch_size + 1,
            (len(all_sections) - 1) // batch_size + 1,
            len(batch),
            elapsed,
        )

    logger.info("索引完成！共 {} 块已写入集合 {}", len(all_sections), collection_name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="知识库文档一键索引")
    parser.add_argument("--docs-dir", default="./rag_kb/documents", help="文档目录")
    parser.add_argument("--host", default="chromadb", help="ChromaDB 地址")
    parser.add_argument("--port", type=int, default=8000, help="ChromaDB 端口")
    parser.add_argument("--collection", default="company_kb", help="集合名称")
    args = parser.parse_args()

    index_documents(
        docs_dir=args.docs_dir,
        chroma_host=args.host,
        chroma_port=args.port,
        collection_name=args.collection,
    )
