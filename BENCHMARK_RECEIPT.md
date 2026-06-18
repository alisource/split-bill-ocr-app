# Benchmark Receipt Extraction (Streamlit + Local/Inferred)

## Tujuan
Menghasilkan **analisis kinerja** ekstraksi bill dari foto nota dengan minimal **2 kriteria**:
1) **Kualitas hasil** (kualitatif)
2) **Kecepatan inference** (kuantitatif: latency)

## A. Siapkan dataset uji
1. Siapkan minimal **2 foto nota** (mis. `WhatsApp Image 2026-06-17...jpeg` dan `WhatsApp Image 2026-06-18...jpeg`).
2. Pastikan foto yang dipakai sama persis untuk tiap model.

## B. Pilih minimal 2 model
Contoh skenario yang sudah ada di repo sekarang:
- Model 1: **Donut OCR-free lokal** (`naver-clova-ix/donut-base-finetuned-cord-v2`)
- Model 2: **Gemini** (API) atau **MOCK** untuk placeholder.

Catatan: Untuk memenuhi permintaan “riset minimal 2 model ekstraksi receipt”, idealnya model ke-2 juga OCR-free (HF). Jika belum ada, Gemini tetap bisa dipakai sebagai model ke-2 (API) selama hasil dan latency diukur.

## C. Format evaluasi hasil (kualitatif)
Untuk setiap foto dan setiap model, nilai:
- **Subtotal**: terdeteksi benar/tiada
- **Total bill**: terdeteksi benar/tiada
- **Items**: apakah daftar item ada dan mendekati (benar/salah/hilang)
- **Additional charges**: terdeteksi benar/tidak

Gunakan skala sederhana (agar cepat):
- 0 = tidak ada / sangat salah
- 1 = ada tapi tidak akurat
- 2 = cukup akurat (mendekati)
- 3 = akurat

Contoh tabel:

| Foto | Model | Subtotal | Total | Items | Additional | Catatan kualitatif |
|---|---|---:|---:|---:|---:|---|

## D. Cara mengukur kecepatan inference (latency)
Ukur 2 metrik:
1. **Load time** (waktu sampai model siap)
2. **Inference time** per foto (durasi generate/prediksi)

Saran pengukuran:
- Lakukan 1x “warm-up” (untuk menghindari efek cache/disk) bila model lokal.
- Kemudian jalankan inference minimal **3 kali** per foto dan ambil rata-rata.

Target output yang dicatat:
- `t_load` (detik)
- `t_infer_avg` (detik)
- `t_infer_p95` (opsional)

## E. Metode pelaporan yang rapi
Buat laporan analisis dengan struktur:
1. Ringkasan eksperimen
2. Tabel kualitas hasil (kualitatif)
3. Tabel latency (kuantitatif)
4. Analisis tambahan:
   - Error mode yang sering muncul (mis. subtotal/total kebalik, items kosong)
   - Stabilitas hasil (konsisten atau berubah)
   - Dampak ukuran foto (resolusi)
5. Rekomendasi satu model untuk prototype final:
   - Pertimbangkan trade-off: kualitas vs kecepatan vs kemudahan integrasi.

## F. Template isian final (silakan copy)

### 1) Kualitas hasil (kualitatif)
Isi tabel untuk masing-masing foto dan model.

### 2) Kecepatan inference
Catat hasil:
- Donut local: 
  - `t_load = ...`
  - `t_infer_avg_foto1 = ...`, `t_infer_avg_foto2 = ...`
- Gemini:
  - `t_load = ...` (biasanya kecil)
  - `t_infer_avg_foto1 = ...`, `t_infer_avg_foto2 = ...`

### 3) Kesimpulan
Bandingkan dan pilih salah satu model.

---
## Catatan penting
- Donut lokal: inference pertama setelah download biasanya paling lambat; pastikan `t_load` dan `t_infer` dicatat terpisah.
- Jika items dari receipt tidak diekstrak akurat (kosong), pastikan laporan tetap menyebut keterbatasan itu.

