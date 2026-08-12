"""文档预处理脚本

将公司制度文档（PDF/Word）统一清洗格式：
- 去除页眉页脚、水印等冗余信息
- 提取标题层级
- 输出纯文本便于切片
"""
import re
from pathlib import Path

from loguru import logger


def clean_pdf(pdf_path: str) -> str:
    """清洗 PDF 文档，去除页眉页脚水印"""
    from pypdf import PdfReader

    reader = PdfReader(pdf_path)
    text_parts = []
    for page in reader.pages:
        text = page.extract_text() or ""
        # 去除常见水印关键词
        text = re.sub(r"(?i)(confidential|内部资料|机密|第\d+页)", "", text)
        # 去除多余空白
        text = re.sub(r"\n{3,}", "\n\n", text)
        text_parts.append(text.strip())
    return "\n\n".join(text_parts)


def clean_docx(docx_path: str) -> str:
    """清洗 Word 文档"""
    from docx import Document

    doc = Document(docx_path)
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    return "\n\n".join(paragraphs)


def preprocess_documents(input_dir: str, output_dir: str) -> None:
    """批量预处理文档"""
    input_path = Path(input_dir)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    for doc_file in input_path.glob("*"):
        if doc_file.suffix.lower() == ".pdf":
            text = clean_pdf(str(doc_file))
        elif doc_file.suffix.lower() in (".docx", ".doc"):
            text = clean_docx(str(doc_file))
        else:
            logger.warning("不支持的文件格式: {}", doc_file)
            continue

        output_file = output_path / f"{doc_file.stem}.txt"
        output_file.write_text(text, encoding="utf-8")
        logger.info("已清洗: {} → {} ({} 字符)", doc_file.name, output_file.name, len(text))


if __name__ == "__main__":
    preprocess_documents("./documents", "./processed")
