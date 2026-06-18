# Split Bill Struk AI (Streamlit Prototype)

## Status
Prototype ini sudah memiliki:
- Upload gambar struk/nota
- Ekstraksi data bill via **Gemini API** (ada mode `MOCK` untuk uji tanpa API key)
- UI ringkasan pembagian berbasis item (struktur: item, subtotal, additional charges, total)

Namun, untuk memenuhi requirement assignment secara penuh, perlu ditambahkan:
- UI input nama orang + pemilihan “siapa bayar tiap item”
- Validasi bahwa total bayar seluruh orang = total bill dan tiap item dialokasikan sesuai pilihan user


Deliverable tugas (assignment) Anda juga meminta:
- riset minimal 2 model OCR-free + analisis akurasi/kecepatan
- implementasi pilihan siapa yang membayar untuk tiap item
- evaluasi kualitatif + README + demo video

Bagian tersebut membutuhkan eksperimen notebook + struktur repo tambahan yang belum ditambahkan di commit ini.

## Cara menjalankan

a) Install dependencies
```bash
python -m pip install -r requirements.txt
```

b) Jalankan Streamlit
```bash
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

## Setup API Key Gemini
Buat environment variable berikut:
- `GEMINI_API_KEY`

Contoh (Windows PowerShell):
```powershell
$env:GEMINI_API_KEY="YOUR_KEY"
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

## Struktur data output ekstraksi
Model ekstraksi menghasilkan:
- `items[]`: `{name, quantity, price_per_item, total_item_price}`
- `subtotal`
- `additional_charges[]`: `{charge_name, amount}`
- `total_bill`

## Catatan
Jika Anda ingin aplikasi ini benar-benar memenuhi seluruh requirement assignment, selanjutnya perlu:
1) Menambahkan UI untuk **input nama orang** dan **select “siapa bayar tiap item”**.
2) Menambahkan validasi bahwa **jumlah total bayar per orang = total bill**.
3) Menambahkan folder riset: notebook `.ipynb`, log performa, analisis minimal 2 model (OCR-free) + 2 foto nota.

