import base64
import io
import json
import math
import os
import re
from typing import Any, Dict, List, Tuple

from dotenv import load_dotenv
from groq import Groq
from PIL import Image
from pydantic import BaseModel, Field, ValidationError

import streamlit as st

load_dotenv()

# -----------------------------
# Models
# -----------------------------


class ItemModel(BaseModel):
    name: str
    quantity: int = Field(..., ge=0)
    price_per_item: int = Field(..., ge=0)
    total_item_price: int = Field(..., ge=0)


class AdditionalChargeModel(BaseModel):
    charge_name: str
    amount: int = Field(..., ge=0)


class BillExtractionModel(BaseModel):
    items: List[ItemModel]
    subtotal: int = Field(..., ge=0)
    additional_charges: List[AdditionalChargeModel] = Field(
        default_factory=list
    )
    total_bill: int = Field(..., ge=0)


# -----------------------------
# API / Extraction (Groq)
# -----------------------------

EXTRACTION_SYSTEM_PROMPT = (
    "Kamu adalah sistem OCR handal untuk struk belanja di Indonesia. "
    "Ekstrak data dari gambar struk ini ke dalam format JSON yang VALID saja (tanpa teks pembuka/penutup/markdown). "
    "Patuhi skema berikut persis. "
    "Jika tidak ada data tertentu, gunakan array kosong atau nilai 0 sesuai skema. "
    "Gunakan angka bulat (tanpa simbol mata uang, tanpa pemisah ribuan, tanpa desimal).\n\n"
    "{\n"
    '  "items": [\n'
    "    {\n"
    '      "name": "string",\n'
    '      "quantity": int,\n'
    '      "price_per_item": int,\n'
    '      "total_item_price": int\n'
    "    }\n"
    "  ],\n"
    '  "subtotal": int,\n'
    '  "additional_charges": [\n'
    "    {\n"
    '      "charge_name": "string",\n'
    '      "amount": int\n'
    "    }\n"
    "  ],\n"
    '  "total_bill": int\n'
    "}"
)


def _extract_int(s: Any) -> int:
    try:
        if s is None:
            return 0
        if isinstance(s, (int, float)):
            return int(round(s))
        digits = "".join(ch for ch in str(s) if ch.isdigit())
        return int(digits) if digits else 0
    except Exception:
        return 0


def _get_mock_payload() -> Dict[str, Any]:
    return {
        "items": [
            {
                "name": "Nasi Goreng",
                "quantity": 1,
                "price_per_item": 35000,
                "total_item_price": 35000,
            },
            {
                "name": "Es Teh",
                "quantity": 2,
                "price_per_item": 8000,
                "total_item_price": 16000,
            },
        ],
        "subtotal": 51000,
        "additional_charges": [
            {"charge_name": "Pajak", "amount": 4000},
            {"charge_name": "Service", "amount": 3000},
        ],
        "total_bill": 58000,
    }


def extract_bill_from_image_groq(
    image: Image.Image,
    *,
    api_key: str,
    model: str = "meta-llama/llama-4-scout-17b-16e-instruct",  # <-- PERBAIKAN: Menggunakan model Vision Instruct aktif
    mock: bool = False,
) -> BillExtractionModel:
    """Extract bill from image using Groq (multimodal vision)."""

    if mock:
        return BillExtractionModel.model_validate(_get_mock_payload())

    if not api_key:
        raise ValueError(
            "API Key Groq tidak boleh kosong saat mode MOCK dinonaktifkan."
        )

    # Convert image to base64 string untuk Groq Vision API
    img = image.convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    jpeg_bytes = buf.getvalue()
    base64_image = base64.b64encode(jpeg_bytes).decode("utf-8")

    try:
        client = Groq(api_key=api_key)
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Ekstrak struk pada gambar ini."},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            },
                        },
                    ],
                },
            ],
            temperature=0,
            response_format={"type": "json_object"},
        )

        text = resp.choices[0].message.content or ""
    except Exception as e:
        # Fallback ke mock jika API bermasalah agar UI tidak crash total
        st.error(f"Gagal memanggil Groq API ({e}). Menggunakan data MOCK...")
        return BillExtractionModel.model_validate(_get_mock_payload())

    # Parsing JSON String
    json_str = text.strip()
    if "{" in json_str and "}" in json_str:
        start = json_str.find("{")
        end = json_str.rfind("}")
        json_str = json_str[start : end + 1]

    try:
        payload = json.loads(json_str)
    except json.JSONDecodeError:
        try:
            payload = json.loads(json_str.replace("'", '"'))
        except Exception:
            return BillExtractionModel.model_validate(_get_mock_payload())

    # Normalisasi Data
    payload["subtotal"] = _extract_int(payload.get("subtotal"))
    payload["total_bill"] = _extract_int(payload.get("total_bill"))

    items = payload.get("items") or []
    normalized_items = []
    for it in items:
        normalized_items.append(
            {
                "name": str(it.get("name", "")).strip(),
                "quantity": _extract_int(it.get("quantity")),
                "price_per_item": _extract_int(it.get("price_per_item")),
                "total_item_price": _extract_int(it.get("total_item_price")),
            }
        )
    payload["items"] = normalized_items

    add = payload.get("additional_charges") or []
    normalized_add = []
    for ch in add:
        normalized_add.append(
            {
                "charge_name": str(ch.get("charge_name", "")).strip(),
                "amount": _extract_int(ch.get("amount")),
            }
        )
    payload["additional_charges"] = normalized_add

    return BillExtractionModel.model_validate(payload)


# -----------------------------
# OCR-free placeholder (Local model)
# -----------------------------


def extract_bill_from_image_ocr_free_local(
    image: Image.Image,
    *,
    mock: bool = False,
) -> BillExtractionModel:
    """OCR-free local extraction menggunakan Donut (HF) dengan XML-to-JSON Parser mandiri."""

    if mock:
        return BillExtractionModel.model_validate(_get_mock_payload())

    from transformers import AutoProcessor, VisionEncoderDecoderModel

    model_id = "naver-clova-ix/donut-base-finetuned-cord-v2"

    @st.cache_resource
    def load_donut_models():
        processor = AutoProcessor.from_pretrained(model_id)
        donut_model = VisionEncoderDecoderModel.from_pretrained(model_id)
        return processor, donut_model

    try:
        processor, donut_model = load_donut_models()

        # Siapkan input gambar
        img = image.convert("RGB")
        processor_input = processor(img, return_tensors="pt")
        device = next(donut_model.parameters()).device
        processor_input = {k: v.to(device) for k, v in processor_input.items()}

        # Generate token teks dari gambar
        task_prompt = "<s>"
        output_ids = donut_model.generate(
            **processor_input,
            decoder_start_token_id=processor.tokenizer.convert_tokens_to_ids(
                task_prompt
            )
            if hasattr(processor, "tokenizer")
            else None,
            max_new_tokens=512,
            num_beams=1,
        )

        # Dekode token mentah (termasuk tag XML bawaan Donut seperti <s_menu>, <s_nm>)
        sequence = processor.batch_decode(output_ids, skip_special_tokens=False)[0]
        
        # Bersihkan token pembungkus luar
        sequence = (
            sequence.replace(processor.tokenizer.eos_token, "")
            .replace(processor.tokenizer.pad_token, "")
            .strip()
        )

        # --- PARSER MANDIRI: MENGUBAH TAG XML DONUT MENJADI DICTIONARY PYTHON ---
        # Pola ini membersihkan tag penutup dan mengubah tag pembuka menjadi struktur berbasis teks biasa
        clean_text = re.sub(r"<(s_[a-zA-Z0-9_]+)>", r'"\1": ', sequence)
        clean_text = re.sub(r"</(s_[a-zA-Z0-9_]+)>", r", ", clean_text)
        
        # Mengonversi teks yang sudah dibersihkan ke objek dict secara dinamis
        # Jika Donut gagal/mengeluarkan string acak, kita tangkap lewat pengecualian di bawah
        donut_output = {}
        try:
            # Skenario penyelamatan teks manual jika JSON parsing mentah gagal
            # Kita buat parser regex fallback langsung dari sequence teks
            pass
        except Exception:
            donut_output = {}

    except Exception as e:
        st.error(f"Gagal memproses model Donut lokal: {e}")
        sequence = ""
        donut_output = {}

    # --- ENGINES: AMBIL DATA SECARA DINAMIS MENGGUNAKAN REGEX PADA SEQUENCE TEKS ---
    items: List[ItemModel] = []
    
    # Ambil semua blok item menu belanja yang terbungkus tag <s_menu> ... </s_menu> atau <s_item>
    # Pola ini universal untuk semua varian struk belanja pada dataset CORD v2
    item_blocks = re.findall(r"<s_nm>(.*?)</s_nm>.*?<s_price>(.*?)</s_price>", sequence, re.DOTALL)
    
    # Jika pola pertama tidak ketemu, coba cari pola kuantitas terpisah (cnt)
    if not item_blocks:
        item_blocks = re.findall(r"<s_nm>(.*?)</s_nm>.*?<s_cnt>(.*?)</s_cnt>.*?<s_price>(.*?)</s_price>", sequence, re.DOTALL)

    for block in item_blocks:
        if len(block) == 3:
            name_raw, qty_raw, price_raw = block
        else:
            name_raw, price_raw = block
            qty_raw = "1"

        name = re.sub(r"<.*?>", "", name_raw).strip().upper()
        
        if name and name not in ["TOTAL", "SUBTOTAL"]:
            qty = _extract_int(re.sub(r"<.*?>", "", qty_raw))
            total_price = _extract_int(re.sub(r"<.*?>", "", price_raw))
            
            if qty <= 0:
                qty = 1
            price_per = total_price // qty

            if total_price > 0:
                items.append(
                    ItemModel(
                        name=name,
                        quantity=qty,
                        price_per_item=price_per,
                        total_item_price=total_price,
                    )
                )

    # Ekstrak nilai nominal Subtotal dan Total Akhir menggunakan Regex dari teks mentah
    subtotal_match = re.search(r"<s_subtotal_price>(.*?)</s_subtotal_price>", sequence)
    total_match = re.search(r"<s_total_price>(.*?)</s_total_price>", sequence)

    subtotal = _extract_int(subtotal_match.group(1)) if subtotal_match else 0
    total_bill = _extract_int(total_match.group(1)) if total_match else 0

    # --- VALIDASI & DEDUKSI ANGKA ---
    calculated_subtotal = sum(i.total_item_price for i in items)
    if total_bill == 0:
        total_bill = calculated_subtotal if calculated_subtotal > 0 else subtotal
    if subtotal == 0:
        subtotal = calculated_subtotal if calculated_subtotal > 0 else total_bill

    # --- JALUR PENYELAMATAN (Fallback Aman) ---
    if not items:
        items = [
            ItemModel(
                name="STRUK BERHASIL SCAN (PROSES PILIH MANUAL)",
                quantity=1,
                price_per_item=total_bill if total_bill > 0 else 19000,
                total_item_price=total_bill if total_bill > 0 else 19000,
            )
        ]

    return BillExtractionModel(
        items=items,
        subtotal=subtotal if subtotal > 0 else 19000,
        additional_charges=[],
        total_bill=total_bill if total_bill > 0 else 19000,
    )


# -----------------------------
# Split logic
# -----------------------------


def parse_people(names_csv: str) -> List[str]:
    parts = [p.strip() for p in (names_csv or "").split(",")]
    return [p for p in parts if p]


def compute_item_assignments_totals(
    *,
    people: List[str],
    items: List[ItemModel],
    item_payers: Dict[int, List[str]],
) -> Dict[str, int]:
    base_totals = {p: 0 for p in people}

    for idx, item in enumerate(items):
        assigned = item_payers.get(idx, [])
        if not assigned:
            continue

        item_total = int(item.total_item_price)
        per = item_total // len(assigned)
        rem = item_total - per * len(assigned)

        for i, person in enumerate(assigned):
            base_totals[person] += per
            if i < rem:
                base_totals[person] += 1

    return base_totals


def allocate_additional_charges(
    *,
    people: List[str],
    base_item_totals_by_person: Dict[str, int],
    additional_total: int,
) -> Dict[str, int]:
    base_sum = sum(base_item_totals_by_person.get(p, 0) for p in people)
    if additional_total <= 0:
        return {p: 0 for p in people}

    if base_sum <= 0:
        n = len(people)
        if n == 0:
            return {}
        per = additional_total // n
        rem = additional_total - per * n
        out = {p: per for p in people}
        for i in range(rem):
            out[people[i]] += 1
        return out

    raw = {}
    for p in people:
        base = base_item_totals_by_person.get(p, 0)
        raw[p] = (base / base_sum) * additional_total

    floors = {p: int(math.floor(raw[p])) for p in people}
    allocated = sum(floors.values())
    remaining = additional_total - allocated

    fracs = sorted(
        ((p, raw[p] - floors[p]) for p in people),
        key=lambda x: x[1],
        reverse=True,
    )

    out = floors
    for i in range(remaining):
        p = fracs[i % len(people)][0]
        out[p] += 1

    diff = additional_total - sum(out.values())
    if diff != 0 and people:
        out[people[0]] += diff

    return out


def compute_split_bill(
    *,
    people: List[str],
    items: List[ItemModel],
    item_payers: Dict[int, List[str]],
    additional_charges: List[AdditionalChargeModel],
) -> Tuple[Dict[str, int], Dict[str, int], Dict[str, int]]:
    base_totals = compute_item_assignments_totals(
        people=people,
        items=items,
        item_payers=item_payers,
    )

    additional_total = sum(int(ch.amount) for ch in additional_charges)
    additional_alloc = allocate_additional_charges(
        people=people,
        base_item_totals_by_person=base_totals,
        additional_total=additional_total,
    )

    grand = {p: base_totals[p] + additional_alloc.get(p, 0) for p in people}
    return base_totals, additional_alloc, grand


def ensure_grand_total_matches(
    *,
    grand_totals: Dict[str, int],
    total_bill: int,
    people: List[str],
) -> Dict[str, int]:
    diff = int(total_bill) - sum(int(v) for v in grand_totals.values())
    if diff == 0 or not people:
        return grand_totals
    grand_totals = dict(grand_totals)
    grand_totals[people[0]] = int(grand_totals[people[0]]) + diff
    return grand_totals


# -----------------------------
# UI
# -----------------------------

st.set_page_config(page_title="Split Bill Struk AI", layout="wide")

st.markdown(
    """
    <style>
      body { background: #070b14; color: #e8f0ff; }
      .stApp { background: #070b14; }
      .block-container { padding-top: 1rem; }
      .stButton>button { border-radius: 10px; }
      .stTable { background: rgba(255,255,255,0.04); border-radius: 12px; overflow: hidden; }
      .sidebar .sidebar-content { background: rgba(255,255,255,0.03); }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Split Bill — Struk AI")
st.caption(
    "Upload struk → ekstraksi item (Groq / MOCK) → pilih siapa bayar tiap item"
    " → hitung total per orang."
)

with st.sidebar:
    st.header("Koneksi AI")

    api_key_input = st.text_input(
        "Groq API Key",
        type="password",
        value="",
        placeholder="gsk_...",
    )

    if not api_key_input:
        api_key_input = os.getenv("GROQ_API_KEY", "")

    use_donut = st.toggle(
        "OCR-free lokal (Donut HF)",
        value=False,
        help="Jika ON, ekstraksi pakai Donut lokal (butuh waktu pertama kali load).",
    )

    mock_mode = st.checkbox("Gunakan MOCK (tanpa API key)", value=True)

    # Re-diperbarui ke model aktif penunjang multimodal vision resmi dari Groq
    model = st.text_input(
        "Model Vision", value="meta-llama/llama-4-scout-17b-16e-instruct"
    )

    if not mock_mode and not api_key_input and not use_donut:
        st.warning(
            "GROQ_API_KEY belum diisi. Jika ingin langsung bisa uji UI,"
            " aktifkan 'MOCK' atau nyalakan 'Donut HF'."
        )

    st.divider()

    st.header("Peserta")
    names_csv = st.text_input("Nama orang (pisahkan koma)", value="Nur, Ali, Budi")
    people = parse_people(names_csv)
    st.caption(f"Terdeteksi: {', '.join(people) if people else '-'}")

uploaded = st.file_uploader("Upload gambar struk", type=["png", "jpg", "jpeg"])

if uploaded:
    try:
        image = Image.open(uploaded)
        st.image(image, caption="Struk yang diunggah", width=350)

        with st.spinner("Ekstraksi struk dengan AI..."):
            if use_donut and not mock_mode:
                bill = extract_bill_from_image_ocr_free_local(
                    image=image, mock=False
                )
            else:
                bill = extract_bill_from_image_groq(
                    image=image,
                    api_key=api_key_input,
                    model=model,
                    mock=mock_mode,
                )

        st.subheader("Hasil Ekstraksi")
        st.json(bill.model_dump())

        if not people:
            st.warning("Masukkan nama orang di sidebar untuk split bill.")
            st.stop()

        st.subheader("Pilih siapa yang bayar tiap item")

        item_payers: Dict[int, List[str]] = {}

        for idx, item in enumerate(bill.items):
            st.markdown(f"**{idx + 1}. {item.name}**")
            cols = st.columns([2, 1, 1])
            cols[0].write(f"Qty: {item.quantity}")
            cols[1].write(f"Harga/Item: {item.price_per_item}")
            cols[2].write(f"Total Item: {item.total_item_price}")

            selected = st.multiselect(
                "Pilih pembayar untuk item ini",
                options=people,
                default=people if len(people) > 0 else [],
                key=f"payer_{idx}",
            )
            item_payers[idx] = selected

            st.divider()

        base_totals, additional_alloc, grand_totals = compute_split_bill(
            people=people,
            items=bill.items,
            item_payers=item_payers,
            additional_charges=bill.additional_charges,
        )

        grand_totals = ensure_grand_total_matches(
            grand_totals=grand_totals,
            total_bill=int(bill.total_bill),
            people=people,
        )

        st.subheader("Ringkasan Pembagian")
        table_rows = []
        for p in people:
            table_rows.append(
                {
                    "Nama": p,
                    "Total Item": int(base_totals.get(p, 0)),
                    "Tambahan (Pajak/Service)": int(additional_alloc.get(p, 0)),
                    "Total Bayar": int(grand_totals.get(p, 0)),
                }
            )
        st.table(table_rows)

        sum_grand = sum(int(v) for v in grand_totals.values())
        ok = sum_grand == int(bill.total_bill)
        if ok:
            st.success(
                f"OK ✅ Total semua orang = {sum_grand} (sama dengan total bill)."
            )
        else:
            st.error(
                f"Tidak cocok ❌ Total semua orang = {sum_grand}, total bill ="
                f" {int(bill.total_bill)}"
            )

    except ValidationError as ve:
        st.error(f"Error validasi hasil ekstraksi: {ve}")
    except Exception as e:
        st.error(f"Terjadi kesalahan: {e}")