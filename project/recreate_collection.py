"""删除旧集合并重建（使用 bge 嵌入函数）"""
from app.core.chroma_client import get_chroma_client

client = get_chroma_client()
try:
    client.delete_collection("company_kb")
    print("Deleted old collection: company_kb")
except Exception as e:
    print(f"No old collection to delete: {e}")

# 强制创建新集合（使用 bge 嵌入）
from app.core.chroma_client import get_collection

col = get_collection()
print(f"Collection ready: {col.count()} documents")
