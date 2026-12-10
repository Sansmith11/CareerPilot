"""Tests for RAG chunk metadata, scoped retrieval, and retrieval metrics."""

from app.rag.evaluation import evaluate_queries
from app.rag.ingestion import index_resume, split_resume
from app.rag.retriever import retrieve_resume_chunks


def test_resume_chunks_include_source_and_resume_metadata() -> None:
    chunks = split_resume("Career history. " * 150, 42, "profile.docx")
    assert len(chunks) > 1
    assert chunks[0].metadata["resume_id"] == 42
    assert chunks[0].metadata["source_id"] == "resume:42:chunk:0"
    assert chunks[0].metadata["filename"] == "profile.docx"


def test_reindex_upserts_current_chunks_and_removes_stale_ids(monkeypatch) -> None:
    class FakeStore:
        def __init__(self):
            self.upserted = []
            self.deleted = []

        def get(self, where, include):
            assert where == {"resume_id": 42}
            assert include == ["metadatas"]
            return {"ids": ["resume:42:chunk:0", "resume:42:chunk:9"]}

        def add_documents(self, documents, ids):
            self.upserted = ids

        def delete(self, ids):
            self.deleted.extend(ids)

    store = FakeStore()
    monkeypatch.setattr("app.rag.ingestion.get_vector_store", lambda with_embeddings: store)
    count = index_resume("Python engineer experience.", 42, "resume.pdf")
    assert count == 1
    assert store.upserted == ["resume:42:chunk:0"]
    assert store.deleted == ["resume:42:chunk:9"]


def test_retrieval_filters_by_resume_and_preserves_citations(monkeypatch) -> None:
    class FakeStore:
        def similarity_search_with_relevance_scores(self, question, k, filter):
            assert question == "Which database did I use?"
            assert k == 2
            assert filter == {"resume_id": 9}

            class Doc:
                page_content = "Used PostgreSQL in a backend service."
                metadata = {"source_id": "resume:9:chunk:1", "filename": "resume.pdf", "chunk_index": 1}

            return [(Doc(), 0.91)]

    monkeypatch.setattr("app.rag.retriever.get_vector_store", lambda with_embeddings: FakeStore())
    result = retrieve_resume_chunks("Which database did I use?", 9, 2)
    assert result[0]["source_id"] == "resume:9:chunk:1"
    assert result[0]["relevance_score"] == 0.91


def test_retrieval_metrics_calculate_hit_recall_and_mrr() -> None:
    samples = [
        {"question": "q1", "expected_source_ids": ["a", "b"]},
        {"question": "q2", "expected_source_ids": ["c"]},
    ]
    returned = {"q1": [{"source_id": "b"}, {"source_id": "x"}], "q2": [{"source_id": "x"}]}
    metrics = evaluate_queries(samples, 2, lambda query, k: returned[query])
    assert metrics["hit_rate_at_k"] == 0.5
    assert metrics["mean_recall_at_k"] == 0.25
    assert metrics["mean_reciprocal_rank"] == 0.5
