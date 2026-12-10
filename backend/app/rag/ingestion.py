"""Resume text chunking and persistent Chroma indexing."""

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import settings
from app.rag.retriever import get_vector_store


def split_resume(text: str, resume_id: int, filename: str) -> list[Document]:
    """Split extracted resume text into overlap-aware attributed chunks."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.rag_chunk_size,
        chunk_overlap=settings.rag_chunk_overlap,
        add_start_index=True,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_text(text)
    return [
        Document(
            page_content=chunk,
            metadata={
                "resume_id": resume_id,
                "filename": filename,
                "chunk_index": index,
                "source_id": f"resume:{resume_id}:chunk:{index}",
            },
        )
        for index, chunk in enumerate(chunks)
        if chunk.strip()
    ]


def index_resume(text: str, resume_id: int, filename: str) -> int:
    """Replace all chunks for a resume and return the indexed chunk count."""
    documents = split_resume(text, resume_id, filename)
    if not documents:
        raise ValueError("Resume has no text to index")
    store = get_vector_store(with_embeddings=True)
    desired_ids = [doc.metadata["source_id"] for doc in documents]
    existing = store.get(where={"resume_id": resume_id}, include=["metadatas"])
    store.add_documents(documents, ids=desired_ids)
    stale_ids = set(existing.get("ids", [])) - set(desired_ids)
    if stale_ids:
        store.delete(ids=sorted(stale_ids))
    return len(documents)
