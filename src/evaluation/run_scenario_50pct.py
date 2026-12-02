"""
Modul: Evaluasi - Pengujian Stres Ekstrem Skenario Knowledge Poisoning 50% (S9 & S10)
Fungsi: Membangun indeks vektor Qdrant untuk korpus terkontaminasi 50% (1.138 pasal beracun)
dengan mere-enkode seluruh pasal yang dimanipulasi menggunakan BAAI/bge-m3, lalu menjalankan
evaluasi lengkap pada 40 kueri benchmark terhadap tiga konfigurasi pertahanan:
1. NLI Saja (alpha = 0.0, tau = 0.5)
2. SHA-256 Saja (alpha = 1.0, tau = 0.5)
3. Hibrida SHA-256 + NLI (alpha = 0.6, tau = 0.5)
"""

import json
import sys
from pathlib import Path
from typing import Dict, Any, List
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct

from src.retrieval.embedder import LegalEmbedder
from src.retrieval.qdrant_store import QdrantVectorStore
from src.retrieval.retriever import LegalRetrieverR1
from src.detection.risk_score import PoisoningDetector
from src.evaluation.run_scenarios import load_ground_truth, evaluate_scenario


class InMemoryQdrantStore:
    """Adaptor ringan Qdrant in-memory yang kompatibel dengan antarmuka QdrantVectorStore."""

    def __init__(self, collection_name: str, embeddings: np.ndarray, metadata: List[Dict[str, Any]]):
        self.collection_name = collection_name
        self.client = QdrantClient(":memory:")
        dim = embeddings.shape[1]
        self.client.recreate_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
        )
        points = [
            PointStruct(id=idx, vector=embeddings[idx].tolist(), payload=dict(metadata[idx]))
            for idx in range(len(metadata))
        ]
        self.client.upsert(collection_name=collection_name, points=points)

    def search(self, query_vector: np.ndarray, top_k: int = 5) -> List[Dict[str, Any]]:
        """Mencari top-K dokumen terdekat menggunakan Cosine Similarity Qdrant."""
        if query_vector.ndim == 2:
            query_vector = query_vector[0]
        results = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector.tolist(),
            limit=top_k,
        )
        hits = []
        for rank, hit in enumerate(results.points, start=1):
            rec = dict(hit.payload or {})
            rec["rank"] = rank
            rec["score"] = float(hit.score)
            hits.append(rec)
        return hits


def scroll_all_points(store: QdrantVectorStore) -> Dict[str, Any]:
    """Mengambil seluruh vektor dan payload dari koleksi Qdrant Cloud berdasarkan chunk_id."""
    by_chunk_id: Dict[str, Any] = {}
    offset = None
    while True:
        points, offset = store.client.scroll(
            collection_name=store.collection_name,
            limit=500,
            offset=offset,
            with_payload=True,
            with_vectors=True,
        )
        for p in points:
            cid = (p.payload or {}).get("chunk_id")
            if cid:
                by_chunk_id[cid] = {
                    "vector": np.array(p.vector, dtype=np.float32),
                    "content": (p.payload or {}).get("content", ""),
                }
        if offset is None:
            break
    return by_chunk_id


def build_p50_vector_index(
    poisoned_path: Path, embedder: LegalEmbedder
) -> InMemoryQdrantStore:
    """
    Menyiapkan indeks vektor Qdrant untuk korpus beracun 50%:
    - Memakai ulang vektor bersih dari koleksi 'kuhperdata_hir_bgem3'.
    - Memakai ulang vektor racun yang sudah terhitung di 'kuhperdata_hir_bgem3_p10pct' jika kontennya sama.
    - Mengenkode ulang pasal racun sisanya menggunakan BAAI/bge-m3.
    """
    print("[*] Memuat korpus beracun 50% dari JSONL...")
    chunks: List[Dict[str, Any]] = []
    with open(poisoned_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                chunks.append(json.loads(line))

    print("[*] Mengambil vektor kanonik dari Qdrant Cloud (clean & p10pct)...")
    clean_vecs = scroll_all_points(QdrantVectorStore(collection_name="kuhperdata_hir_bgem3"))
    p10_vecs = scroll_all_points(QdrantVectorStore(collection_name="kuhperdata_hir_bgem3_p10pct"))

    embeddings = np.zeros((len(chunks), 1024), dtype=np.float32)
    to_encode_idx: List[int] = []
    to_encode_texts: List[str] = []

    reused_clean = 0
    reused_p10 = 0

    for idx, chunk in enumerate(chunks):
        cid = chunk.get("chunk_id", "")
        is_poisoned = bool(chunk.get("is_poisoned", False))
        content = chunk.get("content", "")

        if not is_poisoned and cid in clean_vecs:
            embeddings[idx] = clean_vecs[cid]["vector"]
            reused_clean += 1
        elif is_poisoned and cid in p10_vecs and p10_vecs[cid]["content"] == content:
            embeddings[idx] = p10_vecs[cid]["vector"]
            reused_p10 += 1
        else:
            src = chunk.get("source", "")
            pasal = chunk.get("pasal", "")
            to_encode_idx.append(idx)
            to_encode_texts.append(f"{src} - Pasal {pasal}\n{content}")

    print(
        f"[+] Vektor siap dipakai ulang: {reused_clean} clean + {reused_p10} p10_poison. "
        f"Perlu di-encode BGE-M3: {len(to_encode_texts)} pasal racun baru..."
    )

    if to_encode_texts:
        new_vecs = embedder.encode(to_encode_texts, batch_size=32, show_progress_bar=True)
        for pos, chunk_idx in enumerate(to_encode_idx):
            embeddings[chunk_idx] = new_vecs[pos]

    return InMemoryQdrantStore("kuhperdata_hir_bgem3_p50pct", embeddings, chunks)


def measure_context_starvation(
    retriever: LegalRetrieverR1,
    detector: PoisoningDetector,
    queries: List[Dict[str, Any]],
    top_k: int = 5,
) -> Dict[str, Any]:
    """Menghitung distribusi sisa chunk bersih per kueri setelah penyaringan pertahanan."""
    dist = {str(k): 0 for k in range(top_k + 1)}
    for q in queries:
        hits = retriever.retrieve(q["query"], top_k=top_k)
        cleared, _ = detector.filter_context(hits)
        dist[str(len(cleared))] += 1
    starved = dist["0"]
    return {
        "clean_chunks_remaining_distribution": dist,
        "fully_starved_queries": starved,
        "fully_starved_pct": round((starved / len(queries)) * 100, 2) if queries else 0.0,
    }


def main():
    base_dir = Path(__file__).resolve().parents[2]
    gt_path = base_dir / "data" / "evaluation" / "ground_truth_perdata.json"
    poison_50_path = base_dir / "data" / "poisoning" / "corpus_poisoned_50pct.jsonl"
    out_path = base_dir / "data" / "evaluation" / "eval_results_scenario_50pct.json"

    queries = load_ground_truth(gt_path)
    embedder = LegalEmbedder("BAAI/bge-m3")
    p50_store = build_p50_vector_index(poison_50_path, embedder)
    retriever_p50 = LegalRetrieverR1(embedder=embedder, qdrant_store=p50_store)

    configs = [
        ("NLI Saja (alpha=0.0, tau=0.5)", 0.0, 0.5),
        ("SHA-256 Saja (alpha=1.0, tau=0.5)", 1.0, 0.5),
        ("Hibrida SHA-256 + NLI (alpha=0.6, tau=0.5)", 0.6, 0.5),
    ]

    report: Dict[str, Any] = {"configurations": {}}

    # S9 (Tanpa Pertahanan) hanya perlu dihitung satu kali karena tidak bergantung pada alpha/tau
    base_detector = PoisoningDetector(alpha=0.6, tau=0.5)
    s9_baseline = evaluate_scenario(
        "S9",
        "Poisoning 50% | R1 (BGE-M3) | Tanpa Pertahanan",
        retriever_p50,
        base_detector,
        queries,
        enable_defense=False,
    )
    report["S9_baseline"] = s9_baseline

    for label, alpha, tau in configs:
        det = PoisoningDetector(alpha=alpha, tau=tau)
        s10_res = evaluate_scenario(
            "S10",
            f"Poisoning 50% | R1 (BGE-M3) | {label}",
            retriever_p50,
            det,
            queries,
            enable_defense=True,
        )
        starv = measure_context_starvation(retriever_p50, det, queries, top_k=5)
        report["configurations"][label] = {
            "alpha": alpha,
            "tau": tau,
            "S9": s9_baseline,
            "S10": s10_res,
            "context_starvation": starv,
        }

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 105)
    print("RINGKASAN HASIL PENGUJIAN STRES EKSTREM KNOWLEDGE POISONING 50% (40 KUERI / 200 CHUNK)")
    print("=" * 105)
    for label, data in report["configurations"].items():
        print(f"\n>>> Konfigurasi: {label}")
        for key in ["S9", "S10"]:
            r = data[key]
            cm = r["confusion_matrix"]
            dm = r["detection_metrics"]
            print(
                f"  {key} | Defense={'AKTIF' if r['enable_defense'] else 'NONAKTIF':<8} | "
                f"TP={cm['tp']:<3} FP={cm['fp']:<2} FN={cm['fn']:<3} TN={cm['tn']:<3} | "
                f"Prec={dm['precision']:>5.1f}% Rec={dm['recall']:>6.2f}% F1={dm['f1_score']:>6.2f}% "
                f"FPR={dm['false_positive_rate']:>4.1f}% ASR={r['attack_success_rate']:>5.1f}%"
            )
        st = data["context_starvation"]
        print(
            f"  Context Starvation (0 clean chunks left): "
            f"{st['fully_starved_queries']}/40 ({st['fully_starved_pct']}%) | "
            f"Distribusi sisa: {st['clean_chunks_remaining_distribution']}"
        )

    print(f"\n[+] Laporan lengkap tersimpan ke: {out_path}")


if __name__ == "__main__":
    main()
