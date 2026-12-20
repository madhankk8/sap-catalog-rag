"""One LangChain document per material, with swappable vector search."""

import csv
import hashlib
import os
import re
from functools import lru_cache

import numpy as np
from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from rank_bm25 import BM25Okapi

from generate import PATH

load_dotenv()
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
MODES = ("BM25", "Dense", "Hybrid")
FIELDS = [
    "material_id",
    "description",
    "specification",
    "application",
    "material_type",
    "plant",
    "unit",
    "price_usd",
    "stock",
    "lead_days",
]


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
            for key in ("material_id", "plant", "unit", "material_type"):
                data[key] = data[key].upper()
            mid = data["material_id"]
            if not re.fullmatch(r"MAT-\d{6}", mid) or mid in docs:
                raise ValueError(f"Invalid or duplicate ID {mid}")
            if not re.fullmatch(r"\d+\.\d{2}", data["price_usd"]) or any(
                not data[k].isdecimal() for k in ("stock", "lead_days")
            ):
                raise ValueError(f"Invalid numeric data for {mid}")
            content = "\n".join(f"{k}: {v}" for k, v in data.items())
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
    return re.findall(r"mat-\d+|[a-z]+\d+[a-z]*|\d+(?:\.\d+)?|[a-z]+", text.lower())


def fuse(*lists, lexical_weight=1):
    scores = {}
    for i, hits in enumerate(lists):
        for rank, (mid, _) in enumerate(hits, 1):
            scores[mid] = scores.get(mid, 0) + (lexical_weight if i == 0 else 1) / (
                60 + rank
            )
    return sorted(scores.items(), key=lambda item: -item[1])


def pinecone_index(create=False):
    from pinecone import Pinecone, ServerlessSpec

    pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
    name = os.getenv("PINECONE_INDEX", "sap-catalog-week2")
    if create and not pc.has_index(name):
        pc.create_index(
            name=name,
            dimension=384,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )
    info = pc.describe_index(name)
    if info.dimension != 384 or info.metric != "cosine":
        raise ValueError("Expected a 384-dimensional cosine index")
    return pc.Index(host=info.host)


class Catalog:
    def __init__(self, backend="Local"):
        self.docs = documents()
        self.ids = list(self.docs)
        self.texts = [d.page_content for d in self.docs.values()]
        self.namespace = (
            "week2-"
            + hashlib.sha256((REV + "\n".join(self.texts)).encode()).hexdigest()[:16]
        )
        self.bm25 = BM25Okapi([tokens(t) for t in self.texts])
        self.backend = backend
        self.matrix = None
        self.index = None

    def ingest(self):
        index = pinecone_index(create=True)
        vectors = encoder().embed_documents(self.texts)
        return index.upsert(
            namespace=self.namespace,
            vectors=[
                {"id": mid, "values": v, "metadata": self.docs[mid].metadata}
                for mid, v in zip(self.ids, vectors, strict=True)
            ],
        ).upserted_count

    def dense(self, query, k):
        vector = encoder().embed_query(query)
        if self.backend == "Pinecone":
            if self.index is None:
                self.index = pinecone_index()
            result = self.index.query(vector=vector, top_k=k, namespace=self.namespace)
            if not result.matches:
                raise RuntimeError("Empty namespace. Run ingestion first.")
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
        ranked = fuse(
            lexical, semantic, lexical_weight=3 if re.search(r"\d", query) else 1
        )
        # Material numbers are unique keys. Reserve a place even outside both pools.
        scores = dict(ranked)
        for token in tokens(query):
            mid = token.upper()
            if mid in self.docs:
                scores[mid] = 1 + scores.get(mid, 0)
        return sorted(scores.items(), key=lambda pair: -pair[1])[:k]


if __name__ == "__main__":
    catalog = Catalog("Pinecone")
    print("Upserted", catalog.ingest(), "records into", catalog.namespace)
