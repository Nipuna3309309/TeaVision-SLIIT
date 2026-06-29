"""
Logbook OCR module — NVIDIA NIM VLM-only pipeline.
Extracts Sri Lankan tea-plantation Pruning-Cycle-Yields logbook data
using NVIDIA NIM Vision Language Models (no Tesseract, no PaddleOCR).

The logbook pages have 3 table sections side-by-side (left, middle, right).
Each section has the same column structure.
"""

from __future__ import annotations

import base64, json, os, re, sys, textwrap, time
from io import BytesIO
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests
from PIL import Image, ImageEnhance, ImageFilter
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

try:
    from dotenv import load_dotenv
    load_dotenv(Path(r"C:\Nipuna\TEST\.env"))
except ImportError:
    pass

# ── PUBLIC CONSTANTS (used by main.py) ──
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "")
OCR_ENGINE = None  # No local OCR engine needed

COL_NAMES = [
    "No", "Month", "Yield_Mo", "Todate", "Annual",
    "Mixture", "N", "P", "K", "Mg/MOP",
    "Zinc", "Urea", "C'cal", "M'ual", "Weeding",
    "Rainfall", "Remarks",
]

# Keys the VLM is asked to return
VLM_KEYS = [
    "No.", "Month", "YIELD_Month", "YIELD_Todate", "YIELD_Annual",
    "FERT_Mixture", "FERT_N", "FERT_P", "FERT_K", "FERT_Mg",
    "FERT_Zinc", "FERT_Urea", "TE_CB8", "TE_Muai",
    "Weeding", "Rain_fall", "REMARKS",
]
VLM_TO_STD = dict(zip(VLM_KEYS, COL_NAMES))
NUMERIC_COLS = {0, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16}

# ── NVIDIA NIM CONFIG ──
NVIDIA_ENDPOINT = "https://integrate.api.nvidia.com/v1/chat/completions"
NVIDIA_MODELS = [
    # Use ONLY the 90b model — the 11b model hallucinates a Jan-Dec
    # sequence without actually reading the cells, returning empty
    # values for every fertilizer / yield / rainfall column.
    "meta/llama-3.2-90b-vision-instruct",
]
NVIDIA_TIMEOUT = 300
NVIDIA_RETRIES = 3
NVIDIA_BACKOFFS = (5, 15, 45)
NVIDIA_B64_INLINE_LIMIT = 350_000
MAX_IMG_SIDE = 2048

# ── EXCEL STYLING ──
_thin = Side(style="thin", color="000000")
BORDER_THIN = Border(left=_thin, right=_thin, top=_thin, bottom=_thin)
FILL_DATA = PatternFill("solid", fgColor="FFFDE7")
FILL_TOTAL = PatternFill("solid", fgColor="BBDEFB")
FILL_HEADER = PatternFill("solid", fgColor="1F6F3F")
FONT_HEADER = Font(name="Arial", bold=True, color="FFFFFF", size=10)


# ══════════════════════════════════════════════════════
# IMAGE HELPERS
# ══════════════════════════════════════════════════════

def _split_thirds(image_bytes) -> Tuple[Image.Image, Image.Image, Image.Image]:
    """Split logbook page into 3 sections (left, middle, right)."""
    img = Image.open(BytesIO(image_bytes)).convert("RGB")
    w, h = img.size
    third = w // 3
    # Add small overlap (3% of width) between sections to avoid cutting columns
    overlap = int(w * 0.03)
    left = img.crop((0, 0, third + overlap, h))
    middle = img.crop((third - overlap, 0, 2 * third + overlap, h))
    right = img.crop((2 * third - overlap, 0, w, h))
    return left, middle, right


def _enhance_for_ocr(pil_img: Image.Image) -> Image.Image:
    """Enhance image contrast and sharpness for better OCR on handwritten text."""
    # Increase contrast to make handwritten ink stand out
    pil_img = ImageEnhance.Contrast(pil_img).enhance(1.4)
    # Sharpen to improve text edges
    pil_img = ImageEnhance.Sharpness(pil_img).enhance(1.5)
    # Slight brightness boost for faded text
    pil_img = ImageEnhance.Brightness(pil_img).enhance(1.05)
    return pil_img


def _downscale(pil_img: Image.Image) -> Image.Image:
    w, h = pil_img.size
    longest = max(w, h)
    if longest > MAX_IMG_SIDE:
        s = MAX_IMG_SIDE / longest
        pil_img = pil_img.resize((int(w * s), int(h * s)), Image.LANCZOS)
    return pil_img


def _to_b64_jpeg(pil_img: Image.Image, quality: int = 90) -> str:
    buf = BytesIO()
    pil_img.save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode()


def _shrink_b64_to_inline(b64: str) -> str:
    """Shrink b64 string under NVIDIA_B64_INLINE_LIMIT by reducing quality/size."""
    if len(b64) <= NVIDIA_B64_INLINE_LIMIT:
        return b64
    img = Image.open(BytesIO(base64.b64decode(b64))).convert("RGB")
    for q in (85, 75, 65, 55, 45):
        candidate = _to_b64_jpeg(img, quality=q)
        if len(candidate) <= NVIDIA_B64_INLINE_LIMIT:
            return candidate
    long_side = max(img.size)
    while long_side > 800:
        long_side = int(long_side / 1.2)
        scale = long_side / max(img.size)
        new_size = (int(img.size[0] * scale), int(img.size[1] * scale))
        smaller = img.resize(new_size, Image.LANCZOS)
        candidate = _to_b64_jpeg(smaller, quality=70)
        if len(candidate) <= NVIDIA_B64_INLINE_LIMIT:
            return candidate
    return candidate


# ══════════════════════════════════════════════════════
# VLM PROMPT & JSON PARSING
# ══════════════════════════════════════════════════════

def _build_prompt(section: str) -> str:
    keys = ", ".join(f'"{k}"' for k in VLM_KEYS)
    return textwrap.dedent(f"""\
        You are a precise OCR assistant for Sri Lankan tea-plantation logbooks.
        This image shows ONE SECTION of a "PRUNING CYCLE YIELDS" logbook page.

        The table has these columns from left to right:
        1. "No." — row number (1, 2, 3, ... up to ~40, then TOTAL)
        2. "Month" — month abbreviation (Jan, Feb, Mar, Apr, May, Jun, Jul, Aug, Sep, Oct, Nov, Dec) or PR/PRN (pruning)
        3. YIELD section:
           - "YIELD_Month" — monthly yield in kg
           - "YIELD_Todate" — cumulative yield to date
           - "YIELD_Annual" — annual yield total
        4. FERTILIZER / DOLOMITE section:
           - "FERT_Mixture" — fertilizer mixture type/amount
           - "FERT_N" — Nitrogen amount
           - "FERT_P" — Phosphorus amount
           - "FERT_K" — Potassium/K amount
           - "FERT_Mg" — Magnesium/MOP amount
           - "FERT_Zinc" — Zinc amount
           - "FERT_Urea" — Urea amount
        5. "TE_CB8" — chemical/commercial application
        6. "TE_Muai" — manual application
        7. "Weeding" — weeding done
        8. "Rain_fall" — rainfall measurement
        9. "REMARKS" — any notes/remarks

        CRITICAL — DO NOT FABRICATE:
        - DO NOT generate a generic "Jan, Feb, Mar, ... Dec" sequence to fill the
          Month column. Read the ACTUAL months written in the image. Many logbook
          rows start mid-year (e.g. Jul, Aug, Sep), have PR/PRN entries between
          months, or skip months entirely.
        - DO NOT leave fertilizer / yield / rainfall columns empty if numbers
          are clearly written in the image. Look CAREFULLY at every cell, even
          if the handwriting is messy or in green/red/blue ink.
        - If you genuinely cannot read a cell, return "" for THAT cell only —
          do not blank-fill the whole row.
        - If you find yourself returning empty strings for most columns, that
          means you are not actually OCR-ing the image. Re-read it.

        General rules:
        - Read EVERY row line by line, top to bottom.
        - Handwritten numbers may be faded or coloured (green, red, blue, black).
        - Numbers: return as strings exactly. E.g. "1256", "48.5", "3071".
        - Diagonal lines or dashes in cells mean the cell is empty → "".
        - "PR" or "PRN" in Month column = the field was pruned that month.
        - TOTAL rows have "No." set to "TOTAL".

        Return ONLY a JSON array. Each element must be an object with these keys:
        [{keys}]

        Output the raw JSON array only. No markdown fences, no explanation.
        Section: {section}
    """)


_JSON_ARRAY_RE = re.compile(r"\[\s*\{.*?\}\s*\]", re.DOTALL)


def _parse_vlm_json(text: str) -> List[Dict]:
    """Best-effort JSON parse with fence-stripping and regex fallback."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        result = json.loads(cleaned)
        if isinstance(result, list):
            return result
    except json.JSONDecodeError:
        pass
    m = _JSON_ARRAY_RE.search(cleaned)
    if m:
        try:
            result = json.loads(m.group(0))
            if isinstance(result, list):
                return result
        except json.JSONDecodeError:
            pass
    objs = []
    for obj_match in re.finditer(r"\{[^{}]+\}", cleaned):
        try:
            objs.append(json.loads(obj_match.group(0)))
        except json.JSONDecodeError:
            continue
    if objs:
        return objs
    raise ValueError(f"Could not parse VLM JSON. Raw start: {text[:200]!r}")


def _vlm_rows_to_standard(raw_rows: List[Dict]) -> List[Dict]:
    out = []
    for nrow in raw_rows:
        if not isinstance(nrow, dict):
            continue
        row = {c: "" for c in COL_NAMES}
        for vk, sk in VLM_TO_STD.items():
            val = str(nrow.get(vk, "")).strip()
            if val:
                row[sk] = val
        if any(v for v in row.values()):
            out.append(row)
    return out


# ══════════════════════════════════════════════════════
# NVIDIA NIM API CALL
# ══════════════════════════════════════════════════════

def _call_nvidia(b64: str, prompt: str, side: str) -> Optional[str]:
    api_key = os.getenv("NVIDIA_API_KEY", "").strip()
    if not api_key:
        print("[OCR] NVIDIA_API_KEY not set in .env")
        return None

    b64 = _shrink_b64_to_inline(b64)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    image_content = {
        "type": "image_url",
        "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
    }
    payload_base = {
        "messages": [{"role": "user",
                      "content": [image_content, {"type": "text", "text": prompt}]}],
        "max_tokens": 8192,
        "temperature": 0.05,
        "stream": False,
    }

    last_err = ""
    for attempt in range(NVIDIA_RETRIES):
        for model in NVIDIA_MODELS:
            payload = {**payload_base, "model": model}
            short = model.split("/")[-1]
            try:
                t0 = time.time()
                print(f"    NVIDIA {short} ({side}) attempt {attempt+1}/{NVIDIA_RETRIES} ...")
                r = requests.post(NVIDIA_ENDPOINT, json=payload,
                                  headers=headers, timeout=NVIDIA_TIMEOUT)
                dt = time.time() - t0
                if r.status_code == 200:
                    text = r.json()["choices"][0]["message"]["content"]
                    print(f"    NVIDIA {short} ({side}) OK {dt:.1f}s - {len(text)} chars")
                    # Print first 500 chars of raw response so we can debug
                    # whether the model is actually OCR-ing or hallucinating.
                    preview = text[:500].replace("\n", " ")
                    print(f"    [{side}] raw VLM response preview: {preview}")
                    return text
                last_err = f"HTTP {r.status_code}: {r.text[:150]}"
                print(f"    NVIDIA {short} ({side}) FAIL: {last_err}")
                if r.status_code in (401, 403):
                    return None
            except requests.exceptions.Timeout:
                last_err = f"Timeout ({NVIDIA_TIMEOUT}s)"
                print(f"    NVIDIA {short} ({side}) {last_err}")
            except Exception as e:
                last_err = str(e)
                print(f"    NVIDIA {short} ({side}) {last_err}")
        if attempt < NVIDIA_RETRIES - 1:
            wait = NVIDIA_BACKOFFS[attempt]
            print(f"    ... backoff {wait}s before retry {attempt+2}/{NVIDIA_RETRIES}")
            time.sleep(wait)

    print(f"    NVIDIA exhausted all {NVIDIA_RETRIES} retries on {side}. Last: {last_err}")
    return None


def _extract_section(pil_img: Image.Image, section: str) -> List[Dict]:
    """Extract data rows from one section of the logbook using VLM."""
    pil_img = _enhance_for_ocr(pil_img)
    pil_img = _downscale(pil_img)
    b64 = _to_b64_jpeg(pil_img)
    prompt = _build_prompt(section)
    print(f"  [{section.upper()}] {pil_img.size[0]}x{pil_img.size[1]}  b64={len(b64)//1024}KB")

    text = _call_nvidia(b64, prompt, section)
    if text is None:
        raise RuntimeError(f"NVIDIA NIM failed for {section} section. "
                           "Check NVIDIA_API_KEY and try again later.")
    raw_rows = _parse_vlm_json(text)
    rows = _vlm_rows_to_standard(raw_rows)
    print(f"  [{section.upper()}] {len(raw_rows)} raw -> {len(rows)} standard rows")
    return rows


# ══════════════════════════════════════════════════════
# PUBLIC API (called by main.py)
# ══════════════════════════════════════════════════════

def init_ocr_engine():
    """No-op — this pipeline uses NVIDIA NIM cloud VLM, no local engine needed."""
    pass


def process_logbook_image(image_bytes, source_name='uploaded image'):
    """Process logbook image using NVIDIA NIM VLM (replaces old PaddleOCR pipeline)."""
    return process_logbook_image_nvidia(image_bytes, source_name)


def process_logbook_image_nvidia(image_bytes, source_name='uploaded image'):
    """Extract logbook data by splitting image into 3 sections (left/middle/right)
    and sending each to NVIDIA NIM VLM for OCR."""
    api_key = os.getenv("NVIDIA_API_KEY", "").strip()
    if not api_key:
        return {'error': 'NVIDIA_API_KEY environment variable is not set.'}
    if not image_bytes:
        return {'error': 'No image data provided.'}

    print('=' * 62)
    print(f'  Input : {source_name}  [NVIDIA NIM VLM engine]')
    print('=' * 62)

    try:
        img = Image.open(BytesIO(image_bytes)).convert("RGB")
    except Exception as e:
        return {'error': f'Invalid image file: {e}'}
    orig_w, orig_h = img.size
    print(f'[1] Image: {orig_w}x{orig_h}px')

    left_pil, middle_pil, right_pil = _split_thirds(image_bytes)
    print(f'[2] Split into 3 sections: left={left_pil.size}, middle={middle_pil.size}, right={right_pil.size}')

    result_tables = {}
    errors = []
    for section, pil_img, sheet_name in [
        ("left",   left_pil,   "Table 1 (Left)"),
        ("middle", middle_pil, "Table 2 (Middle)"),
        ("right",  right_pil,  "Table 3 (Right)"),
    ]:
        try:
            rows = _extract_section(pil_img, section)
            print(f'    {sheet_name}: {len(rows)} rows')
            result_tables[sheet_name] = {'rows': rows, 'data_rows': len(rows)}
        except Exception as e:
            err = f'{section} section failed: {e}'
            print(f'  !! {err}')
            errors.append(err)
            result_tables[sheet_name] = {'rows': [], 'data_rows': 0}

    if errors and all(not info['rows'] for info in result_tables.values()):
        return {'error': '; '.join(errors)}

    return {
        'layout': '3-table',
        'total_tables': len(result_tables),
        'image_size': f'{orig_w}x{orig_h}',
        'tables': result_tables,
        'partial_errors': errors or None,
    }


def export_to_excel(payload):
    """Generate Excel bytes from OCR result payload."""
    if not isinstance(payload, dict):
        raise ValueError('OCR export payload must be a dictionary.')

    tables = payload.get('tables') or {}
    if not tables:
        raise ValueError('No table data available for Excel export.')

    wb = Workbook()
    wb.remove(wb.active)

    for sheet_name, table_info in tables.items():
        rows = table_info.get('rows') or []
        ws = wb.create_sheet(sheet_name[:31])

        # Header row
        for ci, h in enumerate(COL_NAMES, start=1):
            c = ws.cell(row=1, column=ci, value=h)
            c.font = FONT_HEADER
            c.fill = FILL_HEADER
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = BORDER_THIN
        ws.row_dimensions[1].height = 28

        # Data rows
        for ri, row in enumerate(rows, start=2):
            is_total = str(row.get("No", "")).upper() == "TOTAL"
            for ci, key in enumerate(COL_NAMES, start=1):
                val = row.get(key, "")
                c = ws.cell(row=ri, column=ci, value=val)
                c.font = Font(name="Arial", size=10, bold=is_total)
                c.alignment = Alignment(
                    horizontal="center" if ci != 17 else "left",
                    vertical="center"
                )
                c.border = BORDER_THIN
                c.fill = FILL_TOTAL if is_total else FILL_DATA

        # Column widths
        widths = [6, 8, 9, 9, 9, 14, 6, 6, 12, 8, 8, 12, 12, 14, 12, 10, 22]
        for ci, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(ci)].width = w
        ws.freeze_panes = "C2"

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
