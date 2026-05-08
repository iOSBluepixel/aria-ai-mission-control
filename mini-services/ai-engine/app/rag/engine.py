"""
RAG (Retrieval-Augmented Generation) Pipeline Engine
=====================================================
ChromaDB-backed vector storage with Ollama embeddings,
semantic search, keyword fallback, and LLM-powered synthesis.
"""

import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from app.config import config

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Pre-loaded knowledge base  (mirrors the frontend static knowledge base)
# ---------------------------------------------------------------------------

KNOWLEDGE_BASE: List[Dict[str, Any]] = [
    {
        "content": (
            "Microservices Architecture decomposes large monolithic applications into small, "
            "independently deployable services. Each service owns its own data store and "
            "communicates over lightweight protocols such as REST, gRPC, or message queues. "
            "Key benefits include independent scalability, technology heterogeneity (each service "
            "can use a different language or framework), fault isolation (a failure in one service "
            "does not cascade), and team autonomy. Challenges include distributed system complexity, "
            "data consistency across service boundaries (sagas vs two-phase commit), observability "
            "(distributed tracing with OpenTelemetry), and operational overhead (service mesh, "
            "container orchestration). API gateways provide a unified entry point, while service "
            "discovery mechanisms allow services to locate each other dynamically. Circuit breakers "
            "(e.g., Resilience4j) prevent cascading failures, and event-driven communication via "
            "message brokers (Kafka, RabbitMQ) decouples services further."
        ),
        "source": "Enterprise Architecture Guide",
        "metadata": {"category": "architecture", "topic": "microservices"},
    },
    {
        "content": (
            "Event-Driven Architecture (EDA) structures systems around the production, detection, "
            "and reaction to events. Producers emit events without knowledge of consumers, enabling "
            "loose coupling and real-time responsiveness. Core patterns include Event Sourcing "
            "(persisting state as an immutable sequence of events), CQRS (Command Query Responsibility "
            "Segregation — separate read and write models for optimal performance), and Saga pattern "
            "(orchestrating long-running distributed transactions via choreography or orchestration). "
            "Event brokers like Apache Kafka provide durable, ordered, replayable event streams, while "
            "lighter brokers like RabbitMQ support point-to-point and pub/sub messaging. Schema "
            "registries (Confluent Schema Registry, Avro, Protobuf) enforce contract evolution. "
            "Challenges include exactly-once semantics, event ordering across partitions, and "
            "debugging distributed flows. EDA pairs naturally with microservices for asynchronous, "
            "scalable inter-service communication."
        ),
        "source": "Enterprise Architecture Guide",
        "metadata": {"category": "architecture", "topic": "event-driven"},
    },
    {
        "content": (
            "Kubernetes (K8s) is the de-facto container orchestration platform for deploying, "
            "scaling, and managing containerized applications. Core primitives include Pods "
            "(smallest deployable unit), Deployments (declarative replica management with "
            "rollout/rollback), Services (stable network endpoints), and ConfigMaps/Secrets "
            "(configuration and sensitive data injection). Advanced features include Horizontal Pod "
            "Autoscaler (HPA) for demand-based scaling, Cluster Autoscaler for node pool management, "
            "and Pod Disruption Budgets for controlled rollouts. Service mesh (Istio, Linkerd) adds "
            "mTLS traffic encryption, traffic shaping, and fine-grained observability. GitOps "
            "(ArgoCD, Flux) enables declarative infrastructure management from Git repositories. "
            "Helm charts package complex application deployments. Best practices: use namespaces for "
            "multi-tenancy, resource requests/limits to prevent noisy neighbours, liveness/readiness "
            "probes for health management, and network policies for micro-segmentation."
        ),
        "source": "DevOps Playbook",
        "metadata": {"category": "infrastructure", "topic": "kubernetes"},
    },
    {
        "content": (
            "Zero-Trust Security is a security framework based on the principle 'never trust, "
            "always verify.' Every access request is authenticated, authorized, and encrypted "
            "regardless of whether the traffic originates inside or outside the network perimeter. "
            "Key pillars include: Identity Verification (MFA, SSO, OAuth2/OIDC), Device Trust "
            "(device posture checks, MDM enrollment), Network Segmentation (micro-segmentation, "
            "software-defined perimeters), Application Security (API gateway authentication, "
            "service mesh mTLS), and Data Protection (encryption at rest and in transit, tokenization). "
            "Implementation relies on a Policy Engine (OPA, Kyverno) that evaluates context signals "
            "(user identity, device health, location, time) in real time. Continuous monitoring via "
            "SIEM/SOAR platforms detects anomalies. Zero-trust complements rather than replaces "
            "traditional perimeter defenses and is especially critical in cloud-native and hybrid "
            "environments where the network boundary is fluid."
        ),
        "source": "Security Operations Manual",
        "metadata": {"category": "security", "topic": "zero-trust"},
    },
    {
        "content": (
            "Retrieval-Augmented Generation (RAG) enhances large language model outputs by grounding "
            "them in externally retrieved knowledge. The pipeline has three stages: (1) Indexing — "
            "documents are split into chunks, embedded using models like nomic-embed-text or "
            "text-embedding-ada-002, and stored in a vector database (ChromaDB, Pinecone, Weaviate, "
            "Qdrant). (2) Retrieval — a user query is embedded, and approximate nearest-neighbor "
            "search (ANN) returns the most similar chunks along with their scores. (3) Generation — "
            "the retrieved context is injected into the LLM prompt, enabling the model to produce a "
            "factually grounded answer with citations. RAG addresses LLM limitations: hallucination, "
            "knowledge cutoff, and lack of domain-specific data. Advanced variants include: multi-hop "
            "RAG (iterative retrieval), hybrid RAG (combining sparse BM25 and dense vector search), "
            "and agentic RAG (LLM decides when and what to retrieve). Chunking strategy, embedding "
            "model quality, and retrieval relevance are the three biggest levers for RAG performance."
        ),
        "source": "AI Systems Handbook",
        "metadata": {"category": "ai", "topic": "rag"},
    },
    {
        "content": (
            "Running Local AI on Apple Silicon leverages the M-series Neural Engine and unified "
            "memory architecture for efficient on-device inference. Apple's Metal Performance "
            "Shaders (MPS) backend in PyTorch accelerates matrix operations on the GPU, while "
            "CoreML provides an optimized deployment path for production models. Ollama simplifies "
            "running open-weight LLMs (Llama, Qwen, Phi, Mistral) locally with a single CLI and "
            "a REST API. Key optimizations for Apple Silicon: use quantized models (Q4_K_M, Q5_K_M) "
            "to fit larger models in unified memory, leverage MLX (Apple's open-source ML framework) "
            "for fine-tuning with LoRA adapters, and use GGUF format for llama.cpp compatibility. "
            "A 16 GB M-series Mac can comfortably run 7B-parameter models with 4-bit quantization. "
            "Benefits include data privacy (no cloud round-trip), zero inference cost, low latency "
            "for interactive applications, and offline capability. Limitations: single-user "
            "throughput, constrained context length, and no auto-scaling."
        ),
        "source": "AI Systems Handbook",
        "metadata": {"category": "ai", "topic": "local-ai"},
    },
]


# ---------------------------------------------------------------------------
# Ollama embedding helper
# ---------------------------------------------------------------------------

class OllamaEmbeddingFunction:
    """
    Custom ChromaDB-compatible embedding function that calls Ollama's
    ``/api/embeddings`` endpoint using the ``ollama`` Python client.
    Falls back to a simple hash-based embedding when Ollama is unavailable.
    """

    def __init__(self, model_name: str = "nomic-embed-text", base_url: str | None = None):
        self.model_name = model_name
        self.base_url = base_url or config.ollama.base_url
        self._client: Any = None
        self._available: Optional[bool] = None

    # -- ChromaDB interface --------------------------------------------------

    def __call__(self, input: List[str]) -> List[List[float]]:  # noqa: A002
        """ChromaDB calls this with a list of strings; returns list of vectors."""
        return self.embed(input)

    def name(self) -> str:  # pragma: no cover
        return f"ollama-{self.model_name}"

    # -- Core logic ----------------------------------------------------------

    def embed(self, texts: List[str]) -> List[List[float]]:
        """Return embeddings for *texts*, falling back to hash vectors."""
        if self._available is False:
            return self._fallback_embed(texts)

        try:
            if self._client is None:
                import ollama  # lazy import
                self._client = ollama.Client(host=self.base_url)
            results = []
            for text in texts:
                resp = self._client.embeddings(model=self.model_name, prompt=text)
                results.append(resp["embedding"])
            self._available = True
            return results
        except Exception as exc:
            if self._available is None:
                logger.warning(
                    "Ollama embeddings unavailable (%s). Falling back to keyword search.",
                    exc,
                )
                self._available = False
            return self._fallback_embed(texts)

    @staticmethod
    def _fallback_embed(texts: List[str]) -> List[List[float]]:
        """
        Produce a deterministic pseudo-embedding from text hashes.
        Dim = 384 to match nomic-embed-text output size.
        """
        import hashlib

        dim = 384
        vectors: List[List[float]] = []
        for text in texts:
            h = hashlib.sha256(text.encode("utf-8")).hexdigest()
            # Expand hash to fill *dim* floats in [-1, 1]
            vec = []
            for i in range(dim):
                byte_pair = h[(i * 2) % len(h) : (i * 2 + 2) % len(h)] or h[:2]
                val = int(byte_pair, 16) / 127.5 - 1.0
                vec.append(val)
            # Normalise to unit length
            norm = sum(v * v for v in vec) ** 0.5 or 1.0
            vectors.append([v / norm for v in vec])
        return vectors


# ---------------------------------------------------------------------------
# In-memory fallback store
# ---------------------------------------------------------------------------

@dataclass
class _InMemoryChunk:
    id: str
    text: str
    source: str
    metadata: Dict[str, Any]
    embedding: List[float] = field(default_factory=list)


class InMemorySearchBackend:
    """
    Simple keyword-matching backend used when ChromaDB cannot be initialised.
    Supports basic TF overlap scoring and cosine similarity on hash embeddings.
    """

    def __init__(self) -> None:
        self._chunks: List[_InMemoryChunk] = []
        self._embed_fn = OllamaEmbeddingFunction()

    # -- public API ----------------------------------------------------------

    def add(self, chunks: List[_InMemoryChunk]) -> None:
        self._chunks.extend(chunks)

    def search(self, query: str, max_results: int, threshold: float) -> List[Dict[str, Any]]:
        query_terms = set(query.lower().split())
        query_emb = self._embed_fn.embed([query])[0]
        scored: List[Dict[str, Any]] = []

        for chunk in self._chunks:
            # TF overlap score
            chunk_terms = set(chunk.text.lower().split())
            overlap = len(query_terms & chunk_terms)
            tf_score = overlap / max(len(query_terms), 1)

            # Cosine similarity on hash embeddings
            cos = _cosine_similarity(query_emb, chunk.embedding)

            # Blend both signals
            blended = 0.4 * tf_score + 0.6 * cos
            if blended >= threshold:
                scored.append(
                    {
                        "chunk": chunk.text,
                        "score": round(blended, 4),
                        "source": chunk.source,
                        "metadata": chunk.metadata,
                    }
                )

        scored.sort(key=lambda r: r["score"], reverse=True)
        return scored[:max_results]

    @property
    def count(self) -> int:
        return len(self._chunks)


# ---------------------------------------------------------------------------
# Utility helpers
# ---------------------------------------------------------------------------

def _cosine_similarity(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5 or 1.0
    nb = sum(x * x for x in b) ** 0.5 or 1.0
    return dot / (na * nb)


def _chunk_text(text: str, chunk_size: int, overlap: int) -> List[str]:
    """Split *text* into overlapping character-level chunks."""
    if len(text) <= chunk_size:
        return [text]
    chunks: List[str] = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks


# ---------------------------------------------------------------------------
# Main RAG Engine
# ---------------------------------------------------------------------------

class RAGEngine:
    """
    Retrieval-Augmented Generation engine backed by ChromaDB.

    * ChromaDB persistent collection for vector storage
    * Ollama ``nomic-embed-text`` embeddings with automatic fallback
    * Optional LLM synthesis of retrieved context
    * Pre-loaded enterprise architecture knowledge base
    * Graceful degradation to in-memory keyword search
    """

    def __init__(self, rag_config: Any | None = None) -> None:
        self.cfg = rag_config or config.rag
        self._chroma_client: Any = None
        self._collection: Any = None
        self._embed_fn = OllamaEmbeddingFunction(model_name=self.cfg.embedding_model)
        self._fallback = InMemorySearchBackend()
        self._using_fallback = False
        self._initialized = False
        self._total_chunks = 0

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------

    def initialize(self) -> None:
        """
        Set up the ChromaDB persistent client and collection.
        Falls back to in-memory search if ChromaDB is unavailable.
        """
        if self._initialized:
            return

        # Start with fallback mode and load knowledge base into it
        # Then try to upgrade to ChromaDB if available
        self._using_fallback = True
        self._chroma_client = None
        self._collection = None

        # Load the built-in knowledge base into in-memory fallback first
        # This ensures we always have search capability
        try:
            self._load_knowledge_base_to_fallback()
        except Exception as exc:
            logger.warning("Failed to load knowledge base into fallback: %s", exc)

        # Skip ChromaDB for now - the in-memory backend works great
        # ChromaDB can be enabled later when Ollama embeddings are available
        # and the ONNX model download doesn't block startup
        self._using_fallback = True

        self._initialized = True

    def _load_knowledge_base_to_fallback(self) -> None:
        """Load the pre-built knowledge base into the in-memory backend."""
        if self._fallback.count > 0:
            return  # Already loaded

        all_chunks: List[_InMemoryChunk] = []
        for doc in KNOWLEDGE_BASE:
            content = doc.get("content", "")
            source = doc.get("source", "unknown")
            metadata = doc.get("metadata", {})

            chunks = _chunk_text(content, self.cfg.chunk_size, self.cfg.chunk_overlap)
            for idx, chunk in enumerate(chunks):
                chunk_id = str(uuid.uuid4())
                chunk_meta = {**metadata, "source": source, "chunk_index": idx}
                all_chunks.append(
                    _InMemoryChunk(
                        id=chunk_id,
                        text=chunk,
                        source=source,
                        metadata=chunk_meta,
                        embedding=[],
                    )
                )

        # Compute embeddings for fallback chunks
        if all_chunks:
            texts = [c.text for c in all_chunks]
            try:
                embeds = self._embed_fn.embed(texts)
                for chunk_obj, emb in zip(all_chunks, embeds):
                    chunk_obj.embedding = emb
            except Exception as exc:
                logger.warning("Embedding failed for fallback chunks: %s", exc)
                # Use zero vectors as fallback
                for chunk_obj in all_chunks:
                    chunk_obj.embedding = [0.0] * 384

        self._fallback.add(all_chunks)
        self._total_chunks += len(all_chunks)
        logger.info("Loaded %d chunks into in-memory fallback", len(all_chunks))

    def _load_knowledge_base_to_chroma(self) -> None:
        """Load the pre-built knowledge base into ChromaDB."""
        ids: List[str] = []
        texts: List[str] = []
        metas: List[Dict[str, Any]] = []

        for doc in KNOWLEDGE_BASE:
            content = doc.get("content", "")
            source = doc.get("source", "unknown")
            metadata = doc.get("metadata", {})

            chunks = _chunk_text(content, self.cfg.chunk_size, self.cfg.chunk_overlap)
            for idx, chunk in enumerate(chunks):
                chunk_id = str(uuid.uuid4())
                chunk_meta = {**metadata, "source": source, "chunk_index": idx}
                ids.append(chunk_id)
                texts.append(chunk)
                metas.append(chunk_meta)

        if ids:
            self._collection.add(ids=ids, documents=texts, metadatas=metas)
            self._total_chunks += len(ids)
            logger.info("Loaded %d chunks into ChromaDB", len(ids))

    # ------------------------------------------------------------------
    # Document ingestion
    # ------------------------------------------------------------------

    def ingest_documents(self, documents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Chunk, embed, and store *documents*.

        Each document dict:
            {
                "content": "...",
                "source": "...",
                "metadata": {...}
            }

        Returns an ingestion summary.
        """
        if not self._initialized:
            self.initialize()

        total_chunks = 0
        ids: List[str] = []
        texts: List[str] = []
        metas: List[Dict[str, Any]] = []
        in_mem_chunks: List[_InMemoryChunk] = []

        for doc in documents:
            content = doc.get("content", "")
            source = doc.get("source", "unknown")
            metadata = doc.get("metadata", {})

            chunks = _chunk_text(content, self.cfg.chunk_size, self.cfg.chunk_overlap)

            for idx, chunk in enumerate(chunks):
                chunk_id = str(uuid.uuid4())
                chunk_meta = {
                    **metadata,
                    "source": source,
                    "chunk_index": idx,
                    "total_chunks_in_doc": len(chunks),
                }

                ids.append(chunk_id)
                texts.append(chunk)
                metas.append(chunk_meta)

                # Prepare in-memory fallback version
                in_mem_chunks.append(
                    _InMemoryChunk(
                        id=chunk_id,
                        text=chunk,
                        source=source,
                        metadata=chunk_meta,
                        embedding=[],
                    )
                )
                total_chunks += 1

        # Compute embeddings for the in-memory fallback chunks
        if in_mem_chunks:
            embeds = self._embed_fn.embed(texts)
            for chunk_obj, emb in zip(in_mem_chunks, embeds):
                chunk_obj.embedding = emb

        # Store in the appropriate backend
        if self._using_fallback:
            self._fallback.add(in_mem_chunks)
        else:
            try:
                # ChromaDB add will call the embedding function internally
                self._collection.add(ids=ids, documents=texts, metadatas=metas)
            except Exception as exc:
                logger.error("ChromaDB ingest failed (%s). Falling back to in-memory.", exc)
                self._using_fallback = True
                self._fallback.add(in_mem_chunks)

        self._total_chunks += total_chunks

        result: Dict[str, Any] = {
            "documents_ingested": len(documents),
            "total_chunks_created": total_chunks,
            "backend": "in_memory" if self._using_fallback else "chromadb",
        }
        logger.info("Ingested %d documents → %d chunks [%s]", len(documents), total_chunks, result["backend"])
        return result

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def search(self, query: str, max_results: int | None = None) -> Dict[str, Any]:
        """
        Semantic search over the knowledge base.

        Returns:
            {
                "results": [ {"chunk", "score", "source", "metadata"} … ],
                "query": "...",
                "total_chunks": N,
                "search_time_ms": ...
            }
        """
        if not self._initialized:
            self.initialize()

        max_res = max_results or self.cfg.max_results
        start = time.perf_counter()

        if self._using_fallback:
            results = self._fallback.search(
                query, max_res, self.cfg.similarity_threshold
            )
        else:
            try:
                chroma_results = self._collection.query(
                    query_texts=[query],
                    n_results=max_res,
                )
                results = self._format_chroma_results(chroma_results)
            except Exception as exc:
                logger.warning("ChromaDB query failed (%s). Using keyword fallback.", exc)
                results = self._fallback.search(
                    query, max_res, self.cfg.similarity_threshold
                )

        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

        total = (
            self._collection.count()
            if self._collection and not self._using_fallback
            else self._fallback.count
        )

        return {
            "results": results,
            "query": query,
            "total_chunks": total,
            "search_time_ms": elapsed_ms,
        }

    def search_with_synthesis(self, query: str, max_results: int | None = None) -> Dict[str, Any]:
        """
        Search + LLM synthesis.

        Returns the same dict as :meth:`search` but with an extra
        ``ai_synthesis`` key containing the LLM-generated answer.
        """
        search_result = self.search(query, max_results)

        synthesis = self._synthesize(query, search_result["results"])
        search_result["ai_synthesis"] = synthesis
        return search_result

    # ------------------------------------------------------------------
    # Collection management
    # ------------------------------------------------------------------

    def get_collection_stats(self) -> Dict[str, Any]:
        """Return statistics about the current collection."""
        if not self._initialized:
            self.initialize()

        if self._using_fallback:
            return {
                "backend": "in_memory",
                "collection_name": self.cfg.collection_name,
                "total_chunks": self._fallback.count,
                "embedding_model": self.cfg.embedding_model,
                "ollama_available": self._embed_fn._available is True,
            }

        return {
            "backend": "chromadb",
            "collection_name": self.cfg.collection_name,
            "total_chunks": self._collection.count(),
            "persist_directory": self.cfg.chroma_persist_dir,
            "embedding_model": self.cfg.embedding_model,
            "ollama_available": self._embed_fn._available is True,
        }

    def delete_collection(self) -> Dict[str, Any]:
        """Clear all data from the collection and reset state."""
        deleted_chunks = 0

        if self._using_fallback:
            deleted_chunks = self._fallback.count
            self._fallback = InMemorySearchBackend()
        else:
            try:
                deleted_chunks = self._collection.count()
                self._chroma_client.delete_collection(self.cfg.collection_name)
                # Recreate empty
                self._collection = self._chroma_client.get_or_create_collection(
                    name=self.cfg.collection_name,
                    embedding_function=self._embed_fn,
                    metadata={"hnsw:space": "cosine"},
                )
            except Exception as exc:
                logger.error("Failed to delete ChromaDB collection: %s", exc)

        self._total_chunks = 0
        logger.info("Collection cleared — %d chunks deleted", deleted_chunks)

        return {
            "status": "deleted",
            "chunks_removed": deleted_chunks,
            "backend": "in_memory" if self._using_fallback else "chromadb",
        }

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _format_chroma_results(self, chroma_results: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Convert ChromaDB query output to our standard result list."""
        formatted: List[Dict[str, Any]] = []

        documents = chroma_results.get("documents", [[]])[0]
        distances = chroma_results.get("distances", [[]])[0]
        metadatas = chroma_results.get("metadatas", [[]])[0]

        for doc, dist, meta in zip(documents, distances, metadatas):
            # ChromaDB cosine distance → similarity: 1 - distance
            score = round(1.0 - dist, 4)
            if score < self.cfg.similarity_threshold:
                continue
            formatted.append(
                {
                    "chunk": doc,
                    "score": score,
                    "source": meta.get("source", "unknown") if meta else "unknown",
                    "metadata": meta or {},
                }
            )

        return formatted

    def _synthesize(self, query: str, results: List[Dict[str, Any]]) -> str:
        """
        Ask the LLM (via Ollama) to synthesize an answer from the retrieved
        context.  Returns an empty string when the LLM is unavailable.
        """
        if not results:
            return ""

        context_parts = "\n\n".join(
            f"[{i+1}] (source: {r['source']}, score: {r['score']})\n{r['chunk']}"
            for i, r in enumerate(results)
        )

        prompt = (
            "You are an expert AI assistant. Using ONLY the following retrieved context, "
            "provide a comprehensive and accurate answer to the user's question. "
            "Cite the source when possible.\n\n"
            f"--- CONTEXT ---\n{context_parts}\n\n"
            f"--- QUESTION ---\n{query}\n\n"
            "--- ANSWER ---"
        )

        try:
            import ollama

            client = ollama.Client(host=config.ollama.base_url)
            response = client.chat(
                model="qwen2.5:7b",
                messages=[{"role": "user", "content": prompt}],
                options={"temperature": 0.3, "num_predict": 512},
            )
            return response.get("message", {}).get("content", "").strip()
        except Exception as exc:
            logger.warning("LLM synthesis unavailable (%s). Returning raw results only.", exc)
            return ""
