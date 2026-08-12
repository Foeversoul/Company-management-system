"""语义切片脚本

采用语义切片策略：
- 按标题层级 + 语义完整性切分
- 单块长度控制在 300-500 字符
- 块之间保留 10% 重叠避免语义断裂
- 每个 Chunk 附带元数据：文档名称、所属部门、生效日期、保密等级
"""
import re
from pathlib import Path
from typing import Any

from loguru import logger

# 切片参数
CHUNK_MIN_SIZE = 300
CHUNK_MAX_SIZE = 500
OVERLAP_RATIO = 0.1


def split_by_heading(text: str) -> list[str]:
    """按标题层级切分（识别一、二、三 或 # 标记）"""
    # 匹配中文序号标题或 Markdown 标题
    pattern = r"(?=^[一二三四五六七八九十]+[、.\s])|(?=^#+\s)"
    sections = re.split(pattern, text, flags=re.MULTILINE)
    return [s.strip() for s in sections if s.strip()]


def chunk_section(section: str, min_size: int = CHUNK_MIN_SIZE, max_size: int = CHUNK_MAX_SIZE) -> list[str]:
    """将单个段落切分为符合长度要求的块"""
    if len(section) <= max_size:
        return [section]

    chunks = []
    overlap = int(max_size * OVERLAP_RATIO)
    start = 0
    while start < len(section):
        end = start + max_size
        # 尝试在句号处切分，避免切断句子
        if end < len(section):
            for sep in ["。", "；", "\n", "，"]:
                last_sep = section.rfind(sep, start + min_size, end)
                if last_sep > start:
                    end = last_sep + 1
                    break
        chunks.append(section[start:end])
        start = end - overlap  # 保留 10% 重叠
    return chunks


def split_document(text: str, metadata: dict[str, Any]) -> list[dict[str, Any]]:
    """切分文档并附带元数据"""
    sections = split_by_heading(text)
    chunks = []
    for section in sections:
        for chunk in chunk_section(section):
            chunks.append({
                "content": chunk,
                "metadata": {
                    **metadata,
                    "chunk_size": len(chunk),
                },
            })
    return chunks


def split_all_documents(input_dir: str, output_file: str) -> None:
    """批量切分文档"""
    input_path = Path(input_dir)
    all_chunks = []

    for txt_file in input_path.glob("*.txt"):
        text = txt_file.read_text(encoding="utf-8")
        metadata = {
            "document_name": txt_file.stem,
            "department": "all",  # TODO: 根据文档类型映射
            "effective_date": "2026-01-01",
            "security_level": "public",
        }
        chunks = split_document(text, metadata)
        all_chunks.extend(chunks)
        logger.info("{}: 切分为 {} 块", txt_file.name, len(chunks))

    import json
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)
    logger.info("总计 {} 块，已保存到 {}", len(all_chunks), output_file)


if __name__ == "__main__":
    split_all_documents("./processed", "./chunks.json")
