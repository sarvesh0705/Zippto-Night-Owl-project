import os
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

DOCUMENT_NAMES = [
    "MEMO.md",
    "ANSWERS.md",
    "DATA_QUALITY.md",
    "UNIT_ECONOMICS.md",
    "EXPERIMENT.md",
    "AI_JUDGMENT.md",
    "README.md",
]


class RagService:
    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY", "")
        self.embedding_model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
        self.chat_model = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
        self.client = None
        self.chunks = []
        self.embeddings = None
        self._prepare_chunks()
        self._initialize_client()

    def status(self):
        return {
            "configured": bool(self.api_key),
            "embedding_model": self.embedding_model,
            "chat_model": self.chat_model,
            "documents": len(self.chunks),
        }

    def _initialize_client(self):
        if not self.api_key:
            return
        try:
            from openai import OpenAI

            self.client = OpenAI(api_key=self.api_key)
        except Exception:
            self.client = None

    def _prepare_chunks(self):
        for name in DOCUMENT_NAMES:
            path = ROOT / name
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            self.chunks.extend(self._chunk_text(text, name))

        data_sources = [
            "orders_clean.parquet",
            "experiment.csv",
            "weekly_lift.csv",
            "store_cost.csv",
        ]
        for name in data_sources:
            path = DATA / name
            if not path.is_file():
                continue
            try:
                if path.suffix == ".parquet":
                    frame = pd.read_parquet(path)
                else:
                    frame = pd.read_csv(path)
                summary = self._summarize_dataset(name, frame)
                self.chunks.extend(self._chunk_text(summary, f"dataset:{name}"))
            except Exception as exc:
                self.chunks.append({
                    "source": f"dataset:{name}",
                    "text": f"{name} could not be summarized: {exc}",
                })

    def _chunk_text(self, text, source, size=1400, overlap=180):
        text = " ".join(text.split())
        if not text:
            return []
        chunks = []
        start = 0
        while start < len(text):
            end = min(start + size, len(text))
            chunks.append({"source": source, "text": text[start:end]})
            if end == len(text):
                break
            start = end - overlap
        return chunks

    def _summarize_dataset(self, name, frame):
        lines = [
            f"Dataset {name}",
            f"Rows: {len(frame)}",
            f"Columns: {', '.join(str(column) for column in frame.columns)}",
        ]
        if "city" in frame.columns:
            lines.append("City counts: " + str(frame["city"].value_counts().head(20).to_dict()))
        if "is_night" in frame.columns:
            lines.append("Night share: " + str(float(frame["is_night"].mean())))
        if "margin" in frame.columns:
            lines.append("Margin summary: " + str(frame["margin"].describe().round(2).to_dict()))
        if "gmv" in frame.columns:
            lines.append("GMV summary: " + str(frame["gmv"].describe().round(2).to_dict()))
        lines.append(
            "Sample rows: "
            + frame.head(25).to_json(orient="records", date_format="iso")
        )
        return "\n".join(lines)

    def index(self):
        if not self.client or not self.chunks:
            return False
        if self.embeddings is not None:
            return True
        texts = [chunk["text"] for chunk in self.chunks]
        response = self.client.embeddings.create(model=self.embedding_model, input=texts)
        vectors = [item.embedding for item in response.data]
        self.embeddings = np.asarray(vectors, dtype=np.float32)
        norms = np.linalg.norm(self.embeddings, axis=1, keepdims=True)
        self.embeddings = self.embeddings / np.maximum(norms, 1e-12)
        return True

    def retrieve(self, question, limit=5):
        if not self.client:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        self.index()
        response = self.client.embeddings.create(
            model=self.embedding_model,
            input=[question],
        )
        query = np.asarray(response.data[0].embedding, dtype=np.float32)
        query /= max(np.linalg.norm(query), 1e-12)
        scores = self.embeddings @ query
        indices = np.argsort(-scores)[:limit]
        return [
            {
                "source": self.chunks[int(index)]["source"],
                "text": self.chunks[int(index)]["text"],
                "score": float(scores[int(index)]),
            }
            for index in indices
        ]

    def answer(self, question):
        question = question.strip()
        if not question:
            raise ValueError("Question cannot be empty")
        context = self.retrieve(question)
        citations = "\n\n".join(
            f"[Source: {item['source']}]\n{item['text']}" for item in context
        )
        prompt = (
            "Answer only from the provided business data and project documents. "
            "Use exact numbers when available. Clearly say if the context is insufficient. "
            "End with a short Sources section listing the cited source names."
        )
        response = self.client.responses.create(
            model=self.chat_model,
            instructions=prompt,
            input=f"Context:\n{citations}\n\nQuestion:\n{question}",
        )
        return {
            "answer": response.output_text,
            "sources": [
                {"name": item["source"], "score": round(item["score"], 4)}
                for item in context
            ],
        }
