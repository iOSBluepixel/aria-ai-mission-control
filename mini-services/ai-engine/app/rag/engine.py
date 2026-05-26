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

    @staticmethod
    def _clean_texts(texts: Any) -> List[str]:
        """Flatten and stringify input to ensure it is always a flat list of strings."""
        if texts is None:
            return []
        if isinstance(texts, str):
            return [texts]
        
        flat: List[str] = []
        if isinstance(texts, (list, tuple, set)):
            for item in texts:
                if isinstance(item, (list, tuple, set)):
                    flat.extend(OllamaEmbeddingFunction._clean_texts(item))
                else:
                    flat.append(str(item))
        else:
            flat.append(str(texts))
        return flat

    def __call__(self, input: Any) -> List[List[float]]:  # noqa: A002
        """ChromaDB calls this with a list of strings; returns list of vectors."""
        return self.embed(input)

    def embed_query(self, query: Any = "", input: Any = "", *args, **kwargs) -> Any:
        """Embed query string(s) for search, returning appropriate list/vector shape."""
        val = query or input
        is_list = isinstance(val, (list, tuple, set))
        cleaned = self._clean_texts(val)
        res = self.embed(cleaned)
        if is_list:
            return res
        return res[0] if res else [0.0] * 384

    def embed_documents(self, documents: Any = None, input: Any = None, *args, **kwargs) -> List[List[float]]:
        """Embed multiple document strings."""
        docs = documents or input or []
        cleaned = self._clean_texts(docs)
        return self.embed(cleaned)

    def name(self) -> str:  # pragma: no cover
        return f"ollama-{self.model_name}"

    # -- Core logic ----------------------------------------------------------

    def embed(self, texts: Any) -> List[List[float]]:
        """Return embeddings for *texts*, falling back to hash vectors."""
        texts = self._clean_texts(texts)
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

    async def embed_async(self, texts: Any) -> List[List[float]]:
        """Asynchronous version of embed()."""
        texts = self._clean_texts(texts)
        if self._available is False:
            return self._fallback_embed(texts)

        try:
            import httpx
            async with httpx.AsyncClient(base_url=self.base_url, timeout=60.0) as client:
                results = []
                for text in texts:
                    resp = await client.post(
                        "/api/embeddings",
                        json={"model": self.model_name, "prompt": text}
                    )
                    if resp.status_code == 200:
                        results.append(resp.json()["embedding"])
                    else:
                        raise Exception(f"Ollama returned {resp.status_code}")
                self._available = True
                return results
        except Exception as exc:
            if self._available is None:
                logger.warning("Ollama async embeddings unavailable (%s). Falling back.", exc)
                self._available = False
            return self._fallback_embed(texts)

    @staticmethod
    def _fallback_embed(texts: Any) -> List[List[float]]:
        """
        Produce a deterministic pseudo-embedding from text hashes.
        Dim = 384 to match nomic-embed-text output size.
        """
        texts = OllamaEmbeddingFunction._clean_texts(texts)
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
        logger.info("RAG memory-space search query terms: %s", query_terms)
        query_emb = self._embed_fn.embed([query])[0]
        scored: List[Dict[str, Any]] = []

        # If we are using hash embeddings (because Ollama is not accessible)
        is_mock_embedding = self._embed_fn._available is False
        logger.info("Ollama embeddings status: %s (using %s embeddings)", 
                    "Available" if not is_mock_embedding else "Unavailable",
                    "real" if not is_mock_embedding else "mock hash-based")

        for chunk in self._chunks:
            # Better text containment overlap score
            chunk_text_lower = chunk.text.lower()
            matches = 0
            for term in query_terms:
                clean_term = term.rstrip('s').rstrip('es')
                if len(clean_term) >= 3 and clean_term in chunk_text_lower:
                    matches += 1
                elif term in chunk_text_lower:
                    matches += 1
            tf_score = matches / max(len(query_terms), 1)

            # Cosine similarity on hash embeddings
            cos = _cosine_similarity(query_emb, chunk.embedding)

            # Blend signals: if mock embeddings are used, rely more on tf_score (keyword containment)
            if is_mock_embedding:
                blended = 0.8 * tf_score + 0.2 * cos
            else:
                blended = 0.4 * tf_score + 0.6 * cos

            # If using mock fallback, lower threshold slightly to prevent zero-result UI dead ends
            active_threshold = max(0.25, threshold - 0.2) if is_mock_embedding else threshold

            if blended >= active_threshold:
                scored.append(
                    {
                        "chunk": chunk.text,
                        "score": round(blended, 4),
                        "source": chunk.source,
                        "metadata": chunk.metadata,
                    }
                )

        scored.sort(key=lambda r: r["score"], reverse=True)
        logger.info("Search matched %d chunks. Returning top %d.", len(scored), max_results)
        for idx, item in enumerate(scored[:3]):
            logger.info("  - Match #%d: score=%s, source='%s', preview='%s...'", 
                        idx + 1, item["score"], item["source"], item["chunk"][:80].replace('\n', ' '))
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
        self.synthesis_model = getattr(self.cfg, "synthesis_model", "qwen2.5:7b")
        self._chroma_client: Any = None
        self._collection: Any = None
        self._embed_fn = OllamaEmbeddingFunction(model_name=self.cfg.embedding_model)
        self._fallback = InMemorySearchBackend()
        self._using_fallback = False
        self._initialized = False
        self._total_chunks = 0

    def update_config(self, embedding_model: str | None = None, synthesis_model: str | None = None) -> None:
        """Update active embedding and synthesis models at runtime."""
        if embedding_model:
            logger.info("RAG: Updating embedding model to '%s'", embedding_model)
            self.cfg.embedding_model = embedding_model
            self._embed_fn = OllamaEmbeddingFunction(model_name=embedding_model)
            if self._collection:
                self._collection._embedding_function = self._embed_fn
        if synthesis_model:
            logger.info("RAG: Updating synthesis model to '%s'", synthesis_model)
            self.synthesis_model = synthesis_model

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

        try:
            import chromadb
            logger.info("Initializing ChromaDB persistent client at %s", self.cfg.chroma_persist_dir)
            self._chroma_client = chromadb.PersistentClient(path=self.cfg.chroma_persist_dir)
            self._collection = self._chroma_client.get_or_create_collection(
                name=self.cfg.collection_name,
                embedding_function=self._embed_fn,
                metadata={"hnsw:space": "cosine"},
            )
            self._using_fallback = False
            
            # If collection is empty, load the built-in knowledge base
            if self._collection.count() == 0:
                self._load_knowledge_base_to_chroma()
            else:
                # Sync existing ChromaDB database records to local fallback
                self._sync_chroma_to_fallback()
                
            logger.info("ChromaDB initialized successfully. Collection count: %d", self._collection.count())
        except Exception as e:
            logger.warning("ChromaDB initialization failed: %s. Falling back to in-memory storage.", e)
            self._using_fallback = True
            self._chroma_client = None
            self._collection = None

            # Load the built-in knowledge base in the background
            import asyncio
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(self._load_knowledge_base_to_fallback())
            except RuntimeError:
                try:
                    asyncio.run(self._load_knowledge_base_to_fallback())
                except Exception as exc:
                    logger.error("Failed to run fallback loader synchronously: %s", exc)

        self._initialized = True

    def _sync_chroma_to_fallback(self) -> None:
        """Fetch all chunks from ChromaDB and load them into the in-memory fallback search backend."""
        try:
            res = self._collection.get()
            if res and "documents" in res:
                documents = res.get("documents") or []
                ids = res.get("ids") or []
                metadatas = res.get("metadatas") or []
                in_mem_chunks = []
                for cid, doc, meta in zip(ids, documents, metadatas):
                    source = meta.get("source", "Unknown") if meta else "Unknown"
                    in_mem_chunks.append(
                        _InMemoryChunk(
                            id=cid,
                            text=doc,
                            source=source,
                            metadata=meta or {},
                            embedding=[],
                        )
                    )
                self._fallback.add(in_mem_chunks)
                self._total_chunks = len(in_mem_chunks)
                logger.info("Synchronized %d existing chunks from ChromaDB to in-memory fallback.", len(in_mem_chunks))
        except Exception as e:
            logger.error("Failed to sync ChromaDB chunks to fallback: %s", e)

    async def _load_knowledge_base_to_fallback(self) -> None:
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
                # Use the async embedding function
                embeds = await self._embed_fn.embed_async(texts)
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
            
            # Sync to fallback too
            in_mem_chunks = [
                _InMemoryChunk(id=cid, text=txt, source=m.get("source", "unknown"), metadata=m, embedding=[])
                for cid, txt, m in zip(ids, texts, metas)
            ]
            self._fallback.add(in_mem_chunks)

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

        # Always store in the in-memory fallback backend to support hybrid/keyword search fallbacks
        self._fallback.add(in_mem_chunks)

        # Also store in ChromaDB if not strictly using fallback
        if not self._using_fallback:
            try:
                # ChromaDB add will call the embedding function internally
                self._collection.add(ids=ids, documents=texts, metadatas=metas)
            except Exception as exc:
                logger.error("ChromaDB ingest failed (%s). Falling back to in-memory.", exc)
                self._using_fallback = True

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

        if self._using_fallback or self._embed_fn._available is False:
            logger.info("Using in-memory keyword fallback search (ChromaDB deactivated or Ollama offline).")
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
                
                # If ChromaDB vector search returned 0 results, fall back to keyword search over populated memory backend
                if not results:
                    logger.info("ChromaDB vector search returned 0 results. Running keyword fallback search...")
                    results = self._fallback.search(
                        query, max_res, self.cfg.similarity_threshold
                    )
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

    def search_with_synthesis(
        self,
        query: str,
        max_results: int | None = None,
        history: List[Dict[str, str]] | None = None,
    ) -> Dict[str, Any]:
        """
        Search + LLM synthesis with chat history support.

        Returns the same dict as :meth:`search` but with an extra
        ``ai_synthesis`` key containing the LLM-generated answer.
        """
        search_result = self.search(query, max_results)

        synthesis = self._synthesize(query, search_result["results"], history)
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

    def get_all_chunks(self) -> List[Dict[str, Any]]:
        """Return all chunks currently stored in the index."""
        if not self._initialized:
            self.initialize()

        if self._using_fallback:
            return [
                {
                    "chunk": c.text,
                    "source": c.source,
                    "metadata": c.metadata,
                }
                for c in self._fallback._chunks
            ]

        # Fetch from ChromaDB
        try:
            res = self._collection.get()
            results = []
            if res and "documents" in res:
                documents = res.get("documents") or []
                metadatas = res.get("metadatas") or []
                for doc, meta in zip(documents, metadatas):
                    source = meta.get("source", "Unknown") if meta else "Unknown"
                    results.append({
                        "chunk": doc,
                        "source": source,
                        "metadata": meta or {},
                    })
            return results
        except Exception as e:
            logger.error("Failed to get all chunks from ChromaDB: %s", e)
            return []

    def delete_collection(self) -> Dict[str, Any]:
        """Clear all data from the collection and reset state."""
        deleted_chunks = 0

        # Always reset the in-memory fallback store
        self._fallback = InMemorySearchBackend()

        if self._using_fallback:
            deleted_chunks = self._fallback.count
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

        documents = chroma_results.get("documents", [[]])[0] or []
        distances = chroma_results.get("distances", [[]])[0] or []
        metadatas = chroma_results.get("metadatas", [[]])[0] or []

        logger.info("Formatting ChromaDB query results: found %d raw documents.", len(documents))

        for idx, (doc, dist, meta) in enumerate(zip(documents, distances, metadatas)):
            # ChromaDB cosine distance → similarity: 1 - distance
            score = round(1.0 - dist, 4)
            source_name = meta.get("source", "unknown") if meta else "unknown"
            logger.info("Raw ChromaDB Match #%d: source='%s', distance=%f -> similarity_score=%f (threshold=%f)", 
                        idx + 1, source_name, dist, score, self.cfg.similarity_threshold)
            
            if score < self.cfg.similarity_threshold:
                continue
            formatted.append(
                {
                    "chunk": doc,
                    "score": score,
                    "source": source_name,
                    "metadata": meta or {},
                }
            )

        return formatted

    def _synthesize(
        self,
        query: str,
        results: List[Dict[str, Any]],
        history: List[Dict[str, str]] | None = None,
    ) -> str:
        """
        Ask the LLM (via Ollama) to synthesize an answer from the retrieved
        context, supporting chat history. Returns empty on failure.
        """
        if not results:
            logger.warning("Synthesis skipped: retrieved results list is empty. Query: '%s'", query)
            return ""

        context_parts = "\n\n".join(
            f"[{i+1}] (source: {r['source']}, score: {r['score']})\n{r['chunk']}"
            for i, r in enumerate(results)
        )

        system_instruction = (
            "You are the RAG Knowledge Agent, an elite AI Agent operating on top of the retrieved knowledge base.\n"
            "Your task is to analyze the retrieved context and perform the user's requested analytical operations.\n"
            "You have multi-functional capabilities/tools to choose from depending on the request:\n\n"
            "1. EXPLAIN IN DETAIL: Provide deep, comprehensive technical explanations, breakdowns of components, or operational definitions.\n"
            "2. CREATE GRAPH/DIAGRAM: Formulate architectural maps, data flows, or structural diagrams. Always output these using codeblocks containing valid Mermaid syntax (e.g. ```mermaid\\nflowchart TD\\n...\\n```) or clean ASCII block art so the UI can render them.\n"
            "3. DO COMPARISON: Design structured Markdown comparison tables comparing features, systems, configurations, or parameters.\n"
            "4. CREATE SCHEDULE/TIMELINE: Build project execution Gantt-like tables, timelines, or milestone tracks from the dates/steps mentioned.\n\n"
            "GUARDRAILS: Your response must be strictly grounded in and confined to the topics, facts, and documents retrieved from the database. Do not hallucinate external project names or unrelated technologies. Use your vast engineering knowledge to enrich, structure, explain, and organize the retrieved facts in a professional executive format.\n\n"
            f"--- RETRIEVED CONTEXT FROM DATABASE ---\n{context_parts}"
        )

        messages = [{"role": "system", "content": system_instruction}]

        if history:
            # Add existing conversation history
            for msg in history:
                messages.append({"role": msg.get("role", "user"), "content": msg.get("content", "")})
            
            # Check if we need to append the latest query
            last_msg = history[-1] if history else None
            if not last_msg or last_msg.get("content") != query:
                messages.append({"role": "user", "content": query})
        else:
            messages.append({"role": "user", "content": query})

        try:
            import ollama
            model_name = self.synthesis_model or "qwen2.5:7b"
            logger.info("Attempting local LLM synthesis via Ollama using model '%s'...", model_name)
            client = ollama.Client(host=config.ollama.base_url)
            response = client.chat(
                model=model_name,
                messages=messages,
                options={"temperature": 0.2, "num_predict": 1024},
            )
            synthesis_result = response.get("message", {}).get("content", "").strip()
            logger.info("Local LLM synthesis completed successfully. Characters generated: %d", len(synthesis_result))
            return synthesis_result
        except Exception as exc:
            logger.error("Local LLM synthesis failed via Ollama using model '%s': %s", self.synthesis_model, exc)
            return ""
