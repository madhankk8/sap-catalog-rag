"""One LangChain document per field mapping, with swappable vector search."""

import csv
import hashlib
import os
import re
import time
from functools import lru_cache

import numpy as np
from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from rank_bm25 import BM25Okapi

from generate import FIELDS, PATH, TABLES

load_dotenv(PATH.parents[1] / ".env", override=False)
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
MODES = ("BM25", "Dense", "Hybrid")
INDEX = "sap-catalog-week2"
REFERENCE = re.compile(r"\b([A-Z][A-Z0-9]{2,9})[.-]([A-Z][A-Z0-9_]{1,29})\b")


def references(query):
    return {
        f"{t}.{f}"
        for t, f in REFERENCE.findall(query.upper())
        if f"{t}.{f}" in query or f"{t}-{f}" in query or t in TABLES
    }


def documents(path=PATH):
    docs = {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != FIELDS:
            raise ValueError("Unexpected catalog schema")
        for row in reader:
            if None in row or not all(v and v.strip() for v in row.values()):
                raise ValueError(f"Incomplete row {reader.line_num}")
            data = {k: " ".join(v.split()) for k, v in row.items()}
            for key in ("table", "field", "module", "data_type"):
                data[key] = data[key].upper()
            mid = f"{data['table']}.{data['field']}"
            if not REFERENCE.fullmatch(mid) or mid in docs:
                raise ValueError(f"Invalid or duplicate field {mid}")
            content = f"{mid} | {data['business_name']} | {data['entity']} ({data['module']})\n{data['definition']}\nType {data['data_type']} | Example {data['example']}"
            docs[mid] = Document(id=mid, page_content=content, metadata=data)
    return docs


class MiniLM(Embeddings):
    def __init__(self):
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        def fetch(name):
            return hf_hub_download(MODEL, name, revision=REV)

        self.tokenizer = Tokenizer.from_file(fetch("tokenizer.json"))
        self.tokenizer.enable_padding()
        self.tokenizer.enable_truncation(max_length=256)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            fetch("onnx/model.onnx"), options, providers=["CPUExecutionProvider"]
        )

    def embed_documents(self, texts):
        vectors = []
        for start in range(0, len(texts), 16):
            batch = self.tokenizer.encode_batch(texts[start : start + 16])
            ids = np.array([b.ids for b in batch], dtype=np.int64)
            mask = np.array([b.attention_mask for b in batch], dtype=np.int64)
            hidden = self.session.run(
                None,
                {
                    "input_ids": ids,
                    "attention_mask": mask,
                    "token_type_ids": np.zeros_like(ids),
                },
            )[0]
            pooled = (hidden * mask[..., None]).sum(axis=1) / mask.sum(
                axis=1, keepdims=True
            )
            vectors.extend(
                (pooled / np.linalg.norm(pooled, axis=1, keepdims=True)).tolist()
            )
        return vectors

    def embed_query(self, text):
        return self.embed_documents([text])[0]


@lru_cache(maxsize=1)
def encoder():
    return MiniLM()


def tokens(text):
    return re.findall(r"[a-z0-9_]+", text.lower())


def fuse(*lists, lexical_weight=1):
    scores = {}
    for i, hits in enumerate(lists):
        for rank, (mid, _) in enumerate(hits, 1):
            scores[mid] = scores.get(mid, 0) + (lexical_weight if i == 0 else 1) / (
                60 + rank
            )
    return sorted(scores.items(), key=lambda item: -item[1])


def pinecone_index():
    from pinecone import Pinecone

    if os.getenv("PINECONE_INDEX", INDEX) != INDEX:
        raise ValueError("Expected existing index sap-catalog-week2")
    pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
    info = pc.describe_index(INDEX)
    if info.dimension != 384 or info.metric != "cosine":
        raise ValueError("Expected a 384-dimensional cosine index")
    return pc.Index(host=info.host)


class Catalog:
    def __init__(self, backend="Local"):
        self.docs = documents()
        self.ids = list(self.docs)
        self.texts = [d.page_content for d in self.docs.values()]
        self.namespace = (
            "sap-metadata-v1-"
            + hashlib.sha256((REV + "\n".join(self.texts)).encode()).hexdigest()[:16]
        )
        self.bm25 = BM25Okapi([tokens(t) for t in self.texts])
        self.backend = backend
        self.matrix = None
        self.index = None

    def ingest(self):
        index = pinecone_index()
        vectors = encoder().embed_documents(self.texts)
        count = index.upsert(
            namespace=self.namespace,
            vectors=[
                {"id": mid, "values": v, "metadata": self.docs[mid].metadata}
                for mid, v in zip(self.ids, vectors, strict=True)
            ],
        ).upserted_count
        if count != len(self.ids):
            raise RuntimeError("Incomplete metadata upsert")
        for _ in range(30):
            result = index.fetch(ids=self.ids, namespace=self.namespace)
            if set(result.vectors) == set(self.ids):
                return count
            time.sleep(2)
        raise RuntimeError(
            "Metadata upsert acknowledged but not yet visible. Retry verification."
        )

    def dense(self, query, k):
        vector = encoder().embed_query(query)
        if self.backend == "Pinecone":
            if self.index is None:
                self.index = pinecone_index()
            result = self.index.query(vector=vector, top_k=k, namespace=self.namespace)
            if len(result.matches) < min(k, len(self.docs)) or any(
                m.id not in self.docs for m in result.matches
            ):
                raise RuntimeError(
                    "Metadata namespace incomplete. Verify ingestion and retry."
                )
            return [(m.id, m.score) for m in result.matches if m.id in self.docs]
        if self.matrix is None:
            self.matrix = np.array(encoder().embed_documents(self.texts))
        return sorted(zip(self.ids, self.matrix @ vector), key=lambda x: -x[1])[:k]

    def search(self, query, mode, k=5):
        if mode not in MODES or not 1 <= k <= 100:
            raise ValueError("Invalid retrieval settings")
        depth = max(k, 20) if mode == "Hybrid" else k
        if mode != "Dense":
            scores = self.bm25.get_scores(tokens(query))
            lexical = [
                (self.ids[i], float(scores[i]))
                for i in np.argsort(-scores)
                if scores[i] > 0
            ][:depth]
            if mode == "BM25":
                return lexical
        semantic = self.dense(query, depth)
        if mode == "Dense":
            return semantic
        scores = dict(fuse(lexical, semantic))
        # A table-qualified reference is unique. A bare field may span tables.
        requested = references(query)
        words = set(tokens(query))
        for mid, doc in self.docs.items():
            if mid in requested:
                scores[mid] = 1 + scores.get(mid, 0)
            elif doc.metadata["field"].lower() in words:
                scores[mid] = 0.1 + scores.get(mid, 0)
        return sorted(scores.items(), key=lambda pair: -pair[1])[:k]


if __name__ == "__main__":
    catalog = Catalog("Pinecone")
    print("Upserted", catalog.ingest(), "records into", catalog.namespace)
