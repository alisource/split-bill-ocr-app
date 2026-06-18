"""Compatibility shim for legacy imports.

Some workflows/assignments reference `HFReceiptExtractor`.
In this repo, extraction is implemented in `app.py` using:
- Gemini (google-genai) for multimodal extraction
- Donut (naver-clova-ix/donut-base-finetuned-cord-v2) via transformers

This file provides a minimal `extract` API so `import HFReceiptExtractor` works.

If you still have a hard requirement for a specific HFReceiptExtractor implementation,
replace this shim with the original library.
"""

from __future__ import annotations

from typing import Any, Dict, Optional


def extract(*, image: Any, mode: str = "gemini", api_key: str = "", mock: bool = True, **kwargs) -> Dict[str, Any]:
    """Extract bill data from an image.

    Parameters
    - image: PIL.Image (or compatible)
    - mode:
        - "gemini": use Gemini extraction
        - "donut": use local Donut extraction
    - api_key: Gemini API key (needed if mock=False and mode="gemini")
    - mock: if True, Gemini extraction uses built-in MOCK payload.

    Returns: dict matching BillExtractionModel schema.
    """

    # Import locally to avoid heavy imports during module import.
    import app as _app

    mode = (mode or "gemini").lower()

    if mode == "donut":
        bill = _app.extract_bill_from_image_ocr_free_local(image=image, mock=mock)
    else:
        bill = _app.extract_bill_from_image_gemini(
            image=image,
            api_key=api_key,
            model=kwargs.get("model", "gemini-1.5-flash"),
            mock=mock,
        )

    # bill is a Pydantic model with model_dump()
    return bill.model_dump()

