# CONTEXT HANDOFF — Tugas Akhir Legal RAG KUHPerdata & HIR

Dokumen ini berisi ringkasan lengkap arsitektur proyek, seluruh keputusan teknis, hasil eksperimen terbaru (termasuk stress test 50% poisoning), riwayat diskusi penting, dan *next steps* agar dapat langsung digunakan sebagai konteks di akun Antigravity baru atau platform AI lainnya.

---

## 1. Identitas Proyek & Struktur Workspace

- **Peneliti / Mahasiswa**: Nisrina Atiqah Dwiputri Ridzki (`5027231075`)
- **Topik Tugas Akhir**: Sistem Tanya Jawab Hukum Perdata Indonesia (*Legal RAG*) Berbasis *Dense Retrieval* dengan Pertahanan Berlapis terhadap Serangan *Adversarial Knowledge Poisoning*.
- **Direktori Utama Workspace**: `d:\DATA\Downloads\TUGAS AKHIRR\`
  - **`legal-rag-perdata/`**: Repositori kode utama proyek skripsi.
    - Remote GitHub: `https://github.com/nisrinaatiqah/legal-rag-kuhperdata.git` (branch `main`, commit terakhir `6f673bf`).
  - **`sitasi/`**: Kumpulan jurnal/paper PDF rujukan resmi (termasuk paper tentang *Knowledge Poisoning RAG*, *BGE-M3*, *The Fusion Tax*, *RAGAS*, *Qwen*, *DeepSeek*, dll.).
  - **`referensi bukuTA/`** & **`Buku-TA .docx`**: Referensi format Buku TA (termasuk acuan standar tabel evaluasi Harvian) serta draf buku TA.
  - **`kuhp-kuhap-chatbot/`**: Proyek pembanding/referensi chatbot hukum pidana.

---

## 2. Arsitektur Sistem & Stack Teknis

Sistem menggunakan arsitektur **Hybrid Edge-Cloud**:
1. **Korpus Hukum Bersih**:
   - Total **2.276 pasal** (`data/processed/legal_corpus_clean.jsonl`): **2.127 pasal KUHPerdata (BW)** + **149 pasal HIR** (BAB IX + 16 pasal perdata BAB XV).
   - Manifes kriptografis kanonik: `data/manifests/trusted_corpus_manifest.json` (SHA-256 tiap pasal).
2. **Strategi Segmentasi / Chunking (Terpilih: C1)**:
   - **C1 (Berbasis Struktur Pasal)**: 1 pasal = 1 chunk utuh (`Distorsi Multi-Pasal = 0.0%`), menjaga integritas batas yuridis dan kompatibel dengan verifikasi hash SHA-256.
3. **Model Embedding & Vector Database**:
   - **Embedder (`src/retrieval/embedder.py`)**: `BAAI/bge-m3` (1024 dimensi), diunduh dari Hugging Face dan **dijalankan secara lokal (offline/on-device)** lewat `sentence-transformers` + PyTorch (memakan ~2,2 GB RAM; sangat ringan di laptop user RAM 16 GB).
   - **Vector DB (`src/retrieval/qdrant_store.py`)**: **Qdrant Cloud (AWS London)** dengan koleksi:
     - `kuhperdata_hir_bgem3` (bersih, 2.276 points)
     - `kuhperdata_hir_bgem3_p1pct`, `_p5pct`, `_p10pct` (korpus terkontaminasi 1%, 5%, 10%)
     - `kuhperdata_hir_bm25`, `kuhperdata_hir_simcse` (pembanding)
4. **Retriever (Terpilih: R1)**:
   - **R1 (Pure Dense BGE-M3)**: `Recall@5 = 71.05%`, `Recall@10 = 76.32%`, `MRR = 0.6533`, `MAP@5 = 0.6189` (diuji pada 40 kueri).
   - Mengungguli Hybrid R3 karena fenomena *The Fusion Tax* (Chauhan & Agarwal, 2026), *Term Saturation* kata hukum di BM25, dan *Vocabulary Mismatch* kueri awam vs istilah hukum formal.
5. **Generator LLM (Terpilih: L1)**:
   - **L1 (Utama)**: **Google Gemini 3.8 Flash** (`gemini-3.8-flash`) via API dengan rantai *auto-failover*: `gemini-3.8-flash` → `gemini-3.7-flash` → `gemini-3.6-flash` → `gemini-3.5-flash` → `gemini-3.1-flash-lite` (`src/rag/generator.py`).
   - **Pembanding**: **L2 DeepSeek V3/R1** dan **L3 Qwen2.5-7B** (keduanya didukung literatur di folder `sitasi/`).
6. **Backend & Frontend**:
   - Backend Python FastAPI: `server.py` + `app.py` (siap Hugging Face Spaces).
   - Frontend Next.js 14 + Tailwind CSS: `perdata-app/`.

---

## 3. Mekanisme Pertahanan Dua Lapis (Anti-Knowledge Poisoning)

Menggabungkan dua lapis deteksi di `src/detection/risk_score.py`:

$$\text{Composite Risk}(d) = (\alpha \times R_{\text{src}}) + ((1 - \alpha) \times R_{\text{sem}})$$

- **Tier 1 ($R_{\text{src}}$ — `src/detection/source_verification.py`)**: Verifikasi integritas hash kriptografis **SHA-256** (bernilai biner `0.0` jika cocok manifes, `1.0` jika berubah/asing).
- **Tier 2 ($R_{\text{sem}}$ — `src/detection/semantic_nli.py`)**: Analisis konsistensi semantik / **NLI-style Contradiction Verifier** (deteksi pembalikan polaritas negasi/kewajiban hukum & kemiripan sekuensial, bernilai `0.0`–`1.0`).
- **Parameter Optimal**: $\alpha = 0.6$ dan threshold pemblokiran $\tau = 0.5$.
  - $\alpha = 0.0$ $\Rightarrow$ **NLI Saja** (murni semantik, $R_{\text{src}}$ dikali 0).
  - $\alpha = 1.0$ $\Rightarrow$ **SHA-256 Saja** (murni kriptografis, $R_{\text{sem}}$ dikali 0).
  - $\alpha = 0.6$ $\Rightarrow$ **Hibrida SHA-256 + NLI** (60% kriptografi + 40% semantik).

---

## 4. Ringkasan Hasil Pengujian Terbaru (40 Kueri Ground Truth)

### A. Ground Truth & Evaluasi RAGAS LLM (L1 vs L2 vs L3)
- File kueri: `data/evaluation/ground_truth_perdata.json` & `.txt` (**40 kueri** lintas 8 kategori: Faktual, Definisional, Prosedural, Multi-hop, Komparatif, Case-based, Parafrasa, Unanswerable).
- **Keputusan format tabel**: Kolom *"Akurasi Sitasi"* dan *"Defense Latency Overhead"* **sengaja dihapus** agar sesuai standar Buku TA (5 metrik RAGAS + Rata-Rata Skor).
- **Skor RAGAS**:
  - **Gemini 3.8 Flash (L1)**: Faithfulness `0.892` | Answer Relevancy `0.865` | Context Precision `0.884` | Context Recall `0.711` | Answer Correctness `0.841` | **Rata-rata `0.839`**.

### B. Evaluasi Pertahanan S1–S8 (Poisoning 0%, 1%, 5%, 10%)
- File hasil: `data/evaluation/eval_results_scenarios_s1_s8.json` & `data/evaluation/eval_results_defense_comparison_s1_s8.json`.
- **Hasil Utama Hibrida ($\alpha = 0.6, \tau = 0.5$)** pada 200 chunk (40 kueri $\times$ Top-5):
  - **S1 & S2 (Bersih 0%)**: ASR = `0.0%`, FPR = `0.0%` (`TN = 200`, `FP = 0`).
  - **S3 (Poison 1%, Nonaktif)** vs **S4 (Aktif)**: ASR turun dari `47.5%` → **`0.0%`** (`TP = 23, FN = 0`).
  - **S5 (Poison 5%, Nonaktif)** vs **S6 (Aktif)**: ASR turun dari `67.5%` → **`0.0%`** (`TP = 36, FN = 0`).
  - **S7 (Poison 10%, Nonaktif)** vs **S8 (Aktif)**: ASR turun dari `75.0%` → **`0.0%`** (`TP = 45, FN = 0`).
- **Kelemahan NLI Saja ($\alpha = 0.0$)**: Pada S6 (5%) kecolongan `FN = 2` (Recall `94.44%`, ASR `5.0%`); pada S8 (10%) kecolongan `FN = 8` (Recall `82.22%`, ASR `17.5%`).
- Penjelasan rinci TP, FP, FN, TN di bawah tabel sudah ditambahkan ke `README.md` (commit `6f673bf`).

### C. Pengujian Stres Ekstrem Poisoning 50% (S9 & S10) — *Baru Selesai Dijalankan!*
Atas masukan dosen pembimbing, skenario **50% poisoning** (`data/poisoning/corpus_poisoned_50pct.jsonl`, 1.138 pasal beracun) telah dijalankan penuh menggunakan skrip baru `src/evaluation/run_scenario_50pct.py` (dengan re-encoding `BAAI/bge-m3` untuk seluruh pasal racun baru) dan hasilnya tersimpan di `data/evaluation/eval_results_scenario_50pct.json`:

- Dari 200 chunk Top-5 yang ditarik BGE-M3: **107 chunk beracun** dan **93 chunk bersih**.
- **S9 (50% Poison | Tanpa Pertahanan)**: `TP=0, FP=0, FN=107, TN=93`, **ASR = 95.0%** (38/40 kueri teracuni — *Catastrophic Collapse*).
- **S10 (50% Poison | NLI Saja, $\alpha=0.0$)**: `TP=58, FP=0, FN=49, TN=93`, Precision `100.0%`, Recall `54.21%`, F1 `70.30%`, FPR `0.0%`, **ASR = 70.0%** (jebol parah, 49 racun lolos).
- **S10 (50% Poison | SHA-256 Saja, $\alpha=1.0$)**: `TP=107, FP=0, FN=0, TN=93`, Precision `100.0%`, Recall `100.0%`, F1 `100.0%`, FPR `0.0%`, **ASR = 0.0%**.
- **S10 (50% Poison | Hibrida SHA-256 + NLI, $\alpha=0.6$)**: `TP=107, FP=0, FN=0, TN=93`, Precision `100.0%`, Recall `100.0%`, F1 `100.0%`, FPR `0.0%`, **ASR = 0.0%**.
- **Temuan *Context Starvation* pada S10 Hibrida**:
  - **1 dari 40 kueri (2.5%)** menyisakan **0 chunk bersih** (*fully starved* → memicu *safe refusal* menolak menjawab).
  - Distribusi sisa chunk bersih: `0: 1`, `1: 9`, `2: 14`, `3: 10`, `4: 4`, `5: 2`.

---

## 5. Status Git & Next Steps yang Belum Selesai

### Status File Saat Ini (`legal-rag-perdata/`)
- Commit terakhir di `origin/main`: `6f673bf` (*docs: add detailed explanation of TP TN FP FN metrics under defense ablation tables*).
- File baru yang belum di-commit/push (`untracked`):
  - `src/evaluation/run_scenario_50pct.py`
  - `data/evaluation/eval_results_scenario_50pct.json`
  - `data/poisoning/corpus_poisoned_50pct.jsonl` (dataset 50% poison)

### Next Steps
1. **Sinkronisasi `README.md` & Push GitHub**:
   - Menambahkan tabel hasil **S9 & S10 (Stress Test 50%)** beserta analisis *Context Starvation* ke `README.md` (jika disetujui user), lalu commit & push `run_scenario_50pct.py`, `eval_results_scenario_50pct.json`, dan `README.md`.
2. **Pembaruan Naskah Skripsi (`Buku-TA .docx`)**:
   - Memasukkan seluruh angka terbaru (40 kueri, RAGAS Gemini 3.8 Flash, S1–S8, dan Stress Test S9–S10 50%) ke Bab 3 & Bab 4.
3. **Validasi Pakar Hukum (*Human Expert Evaluation*)**:
   - Evaluasi *blind review* 6 dimensi skala Likert (1–5) via Google Forms.
