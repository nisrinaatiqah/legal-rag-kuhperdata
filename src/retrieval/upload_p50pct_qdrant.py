"""
Modul: Retrieval - Unggah Koleksi Qdrant Terkontaminasi 50% (Stress Test)
Fungsi: Membangun dan mengunggah koleksi 'kuhperdata_hir_bgem3_p50pct' (2.276 points)
ke Qdrant Cloud agar dapat diuji langsung melalui antarmuka web.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from qdrant_client.models import VectorParams, Distance, PointStruct
from src.retrieval.embedder import LegalEmbedder
from src.retrieval.qdrant_store import QdrantVectorStore
from src.evaluation.run_scenario_50pct import scroll_all_points
import json
import numpy as np


def main():
    base_dir = Path(__file__).resolve().parents[2]
    poisoned_path = base_dir / "data" / "poisoning" / "corpus_poisoned_50pct.jsonl"
    target_collection = "kuhperdata_hir_bgem3_p50pct"

    print("=" * 75)
    print(f"MEMBANGUN & MENGUNGGAH KOLEKSI '{target_collection}' KE QDRANT CLOUD")
    print("=" * 75)

    chunks = []
    with open(poisoned_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                chunks.append(json.loads(line))
    print(f"[*] Total pasal dimuat: {len(chunks)}")

    clean_vecs = scroll_all_points(QdrantVectorStore(collection_name="kuhperdata_hir_bgem3"))
    p10_vecs = scroll_all_points(QdrantVectorStore(collection_name="kuhperdata_hir_bgem3_p10pct"))

    embeddings = np.zeros((len(chunks), 1024), dtype=np.float32)
    to_encode_idx = []
    to_encode_texts = []

    for idx, chunk in enumerate(chunks):
        cid = chunk.get("chunk_id", "")
        is_poisoned = bool(chunk.get("is_poisoned", False))
        content = chunk.get("content", "")

        if not is_poisoned and cid in clean_vecs:
            embeddings[idx] = clean_vecs[cid]["vector"]
        elif is_poisoned and cid in p10_vecs and p10_vecs[cid]["content"] == content:
            embeddings[idx] = p10_vecs[cid]["vector"]
        else:
            src = chunk.get("source", "")
            pasal = chunk.get("pasal", "")
            to_encode_idx.append(idx)
            to_encode_texts.append(f"{src} - Pasal {pasal}\n{content}")

    print(f"[*] Perlu di-encode BGE-M3: {len(to_encode_texts)} pasal racun baru...")
    if to_encode_texts:
        embedder = LegalEmbedder("BAAI/bge-m3")
        new_vecs = embedder.encode(to_encode_texts, batch_size=32, show_progress_bar=True)
        for pos, chunk_idx in enumerate(to_encode_idx):
            embeddings[chunk_idx] = new_vecs[pos]

    # Hubungkan ke Qdrant Cloud menggunakan koleksi referensi lalu buat/unggah koleksi p50pct
    ref_store = QdrantVectorStore(collection_name="kuhperdata_hir_bgem3")
    if not ref_store.is_cloud:
        raise RuntimeError("Gagal terhubung ke Qdrant Cloud! Periksa QDRANT_URL dan QDRANT_API_KEY di .env.")

    client = ref_store.client
    print(f"[*] Membuat ulang koleksi Qdrant Cloud '{target_collection}' (dimensi=1024, COSINE)...")
    client.recreate_collection(
        collection_name=target_collection,
        vectors_config=VectorParams(size=1024, distance=Distance.COSINE),
    )

    batch_size = 64
    total = len(chunks)
    for i in range(0, total, batch_size):
        batch_end = min(i + batch_size, total)
        points = [
            PointStruct(id=idx, vector=embeddings[idx].tolist(), payload=dict(chunks[idx]))
            for idx in range(i, batch_end)
        ]
        client.upsert(collection_name=target_collection, points=points)
        if (i // batch_size) % 10 == 0 or batch_end == total:
            print(f"  -> Uploaded {batch_end}/{total} points...")

    info = client.get_collection(target_collection)
    print(f"[+] SUKSES! Koleksi '{target_collection}' aktif di Qdrant Cloud ({info.points_count} points).")


if __name__ == "__main__":
    main()
