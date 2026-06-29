#!/usr/bin/env python3

from __future__ import annotations

import argparse, base64, copy, json, os, re, sys, textwrap, time
from io import BytesIO
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests
from PIL import Image
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

try:
    from dotenv import load_dotenv
    load_dotenv(Path(r"C:\Nipuna\TEST\.env"))
except ImportError:
    pass

#  SCHEMA  (matches logbook_ocr.COL_NAMES)
COL_NAMES = [
    "No", "Month", "Yield_Mo", "Todate", "Annual",
    "Mixture", "N", "P", "K", "Mg/MOP",
    "Zinc", "Urea", "C'cal", "M'ual", "Weeding",
    "Rainfall", "Remarks",
]

# Keys the VLM is asked to return (mirrors logbook_ocr.NVIDIA_COLUMNS).
VLM_KEYS = [
    "No.", "Month", "YIELD_Month", "YIELD_Todate", "YIELD_Annual",
    "FERT_Mixture", "FERT_N", "FERT_P", "FERT_K", "FERT_Mg",
    "FERT_Zinc", "FERT_Urea", "TE_CB8", "TE_Muai",
    "Weeding", "Rain_fall", "REMARKS",
]
VLM_TO_STD = dict(zip(VLM_KEYS, COL_NAMES))
NUMERIC_COLS = {0, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16}

#  NVIDIA NIM CONFIG
NVIDIA_ENDPOINT = "https://integrate.api.nvidia.com/v1/chat/completions"
NVIDIA_MODELS = [
    "meta/llama-3.2-90b-vision-instruct",
    "meta/llama-3.2-11b-vision-instruct",
]
NVIDIA_TIMEOUT  = 240
NVIDIA_RETRIES  = 3
NVIDIA_BACKOFFS = (5, 15, 45)
NVIDIA_B64_INLINE_LIMIT = 180_000  # chars — chat-completions inline limit
MAX_IMG_SIDE = 1280

#  EXCEL STYLING
_thin = Side(style="thin", color="000000")
BORDER_THIN  = Border(left=_thin, right=_thin, top=_thin, bottom=_thin)
FILL_DATA    = PatternFill("solid", fgColor="FFFDE7")
FILL_TOTAL   = PatternFill("solid", fgColor="BBDEFB")
FILL_HEADER  = PatternFill("solid", fgColor="1F6F3F")
FONT_HEADER  = Font(name="Arial", bold=True, color="FFFFFF", size=10)


#  IMAGE HELPERS
def split_halves(img_path: Path) -> Tuple[Image.Image, Image.Image]:
    img = Image.open(img_path).convert("RGB")
    w, h = img.size
    return img.crop((0, 0, w // 2, h)), img.crop((w // 2, 0, w, h))


def downscale(pil_img: Image.Image) -> Image.Image:
    w, h = pil_img.size
    longest = max(w, h)
    if longest > MAX_IMG_SIDE:
        s = MAX_IMG_SIDE / longest
        pil_img = pil_img.resize((int(w * s), int(h * s)), Image.LANCZOS)
    return pil_img


def to_b64_jpeg(pil_img: Image.Image, quality: int = 85) -> str:
    buf = BytesIO()
    pil_img.save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode()


def shrink_b64_to_inline(b64: str) -> str:
    """Force the b64 string under NVIDIA_B64_INLINE_LIMIT by reducing
    JPEG quality first, then progressively downscaling. NVIDIA NIM's
    chat-completions only accepts inline base64 — asset_id URLs error 400."""
    if len(b64) <= NVIDIA_B64_INLINE_LIMIT:
        return b64
    img = Image.open(BytesIO(base64.b64decode(b64))).convert("RGB")
    for q in (75, 65, 55, 45, 35):
        candidate = to_b64_jpeg(img, quality=q)
        if len(candidate) <= NVIDIA_B64_INLINE_LIMIT:
            log(f"      shrunk via quality={q} → b64 {len(candidate)//1024}KB")
            return candidate
    long_side = max(img.size)
    while long_side > 480:
        long_side = int(long_side / 1.25)
        scale = long_side / max(img.size)
        new_size = (int(img.size[0] * scale), int(img.size[1] * scale))
        smaller = img.resize(new_size, Image.LANCZOS)
        candidate = to_b64_jpeg(smaller, quality=60)
        if len(candidate) <= NVIDIA_B64_INLINE_LIMIT:
            log(f"      shrunk to {new_size[0]}×{new_size[1]} q60 → b64 {len(candidate)//1024}KB")
            return candidate
    log(f"      WARNING: could not shrink under {NVIDIA_B64_INLINE_LIMIT} chars, sending {len(candidate)//1024}KB")
    return candidate


#  VLM PROMPT
def build_prompt(side: str) -> str:
    keys = ", ".join(f'"{k}"' for k in VLM_KEYS)
    return textwrap.dedent(f"""\
        You are a precise OCR assistant. The image shows ONE half of a
        handwritten Sri Lankan tea-plantation Pruning-Cycle-Yields logbook.

        Extract EVERY data row (skip header rows). Return ONLY a JSON array.
        Each element must be an object with exactly these keys:
        [{keys}]

        Rules:
        - Empty / unreadable cells → "".
        - Numbers as strings, e.g. "12.5", "144".
        - Month abbreviations: Jan, Feb, ... Dec, PR, PRN, TOTAL.
        - "PR" or "PRN" means the field was pruned that month.
        - If a row number is missing, infer from context.
        - Do NOT wrap in markdown fences. Output: just the JSON array.
        Side: {side}
    """)


#  JSON RECOVERY
_JSON_ARRAY_RE = re.compile(r"\[\s*\{.*?\}\s*\]", re.DOTALL)


def parse_vlm_json(text: str) -> List[Dict]:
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


def vlm_rows_to_standard(raw_rows: List[Dict]) -> List[Dict]:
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


#  NVIDIA NIM CALL  (with retry + shrink + inline-only)
def call_nvidia(b64: str, prompt: str, side: str) -> Optional[str]:
    api_key = os.getenv("NVIDIA_API_KEY", "").strip()
    if not api_key:
        log("    NVIDIA_API_KEY not set in .env")
        return None

    b64 = shrink_b64_to_inline(b64)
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
        "max_tokens": 4096,
        "temperature": 0.1,
        "stream": False,
    }

    last_err = ""
    for attempt in range(NVIDIA_RETRIES):
        for model in NVIDIA_MODELS:
            payload = {**payload_base, "model": model}
            short = model.split("/")[-1]
            try:
                t0 = time.time()
                log(f"    NVIDIA {short} ({side}) attempt {attempt+1}/{NVIDIA_RETRIES} …")
                r = requests.post(NVIDIA_ENDPOINT, json=payload,
                                  headers=headers, timeout=NVIDIA_TIMEOUT)
                dt = time.time() - t0
                if r.status_code == 200:
                    text = r.json()["choices"][0]["message"]["content"]
                    log(f"    ✓ NVIDIA {short} ({side}) {dt:.1f}s — {len(text)} chars")
                    return text
                last_err = f"HTTP {r.status_code}: {r.text[:150]}"
                log(f"    ✗ NVIDIA {short} ({side}) {last_err}")
                if r.status_code in (401, 403):
                    return None  # auth issue — won't fix with retries
            except requests.exceptions.Timeout:
                last_err = f"Timeout ({NVIDIA_TIMEOUT}s)"
                log(f"    ✗ NVIDIA {short} ({side}) {last_err}")
            except Exception as e:
                last_err = str(e)
                log(f"    ✗ NVIDIA {short} ({side}) {last_err}")
        if attempt < NVIDIA_RETRIES - 1:
            wait = NVIDIA_BACKOFFS[attempt]
            log(f"    … backoff {wait}s before retry {attempt+2}/{NVIDIA_RETRIES}")
            time.sleep(wait)

    log(f"    NVIDIA exhausted all {NVIDIA_RETRIES} retries on {side}. Last: {last_err}")
    return None


#  HALF EXTRACTION
def extract_half(pil_img: Image.Image, side: str) -> List[Dict]:
    pil_img = downscale(pil_img)
    b64 = to_b64_jpeg(pil_img)
    prompt = build_prompt(side)
    log(f"  [{side.upper()}] {pil_img.size[0]}×{pil_img.size[1]}  b64={len(b64)//1024}KB")

    text = call_nvidia(b64, prompt, side)
    if text is None:
        raise RuntimeError(f"NVIDIA NIM failed for {side} half. "
                           "Check NVIDIA_API_KEY and try again later.")
    raw_rows = parse_vlm_json(text)
    rows = vlm_rows_to_standard(raw_rows)
    log(f"  [{side.upper()}] {len(raw_rows)} raw → {len(rows)} standard rows")
    return rows


#  EXCEL OUTPUT
def write_excel(all_tables: Dict[str, List[Dict]], out_path: Path):
    wb = Workbook()
    wb.remove(wb.active)
    for sheet_name, rows in all_tables.items():
        ws = wb.create_sheet(sheet_name[:31])
        for ci, h in enumerate(COL_NAMES, start=1):
            c = ws.cell(row=1, column=ci, value=h)
            c.font = FONT_HEADER
            c.fill = FILL_HEADER
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = BORDER_THIN
        ws.row_dimensions[1].height = 28
        for ri, row in enumerate(rows, start=2):
            is_total = str(row.get("No", "")).upper() == "TOTAL"
            for ci, key in enumerate(COL_NAMES, start=1):
                val = row.get(key, "")
                c = ws.cell(row=ri, column=ci, value=val)
                c.font = Font(name="Arial", size=10, bold=is_total)
                c.alignment = Alignment(horizontal="center" if ci != 17 else "left",
                                        vertical="center")
                c.border = BORDER_THIN
                c.fill = FILL_TOTAL if is_total else FILL_DATA
        widths = [6, 8, 9, 9, 9, 14, 6, 6, 12, 8, 8, 12, 12, 14, 12, 10, 22]
        for ci, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(ci)].width = w
        ws.freeze_panes = "C2"
    wb.save(out_path)


#  LOGGING
VERBOSE = True


def log(msg: str):
    if VERBOSE:
        print(msg, file=sys.stderr)


#  CLI
def main():
    ap = argparse.ArgumentParser(
        description="Extract Sri Lankan tea logbook pages to Excel via NVIDIA NIM.",
    )
    ap.add_argument("images", nargs="+", type=Path,
                    help="Logbook page images (JPEG / PNG)")
    ap.add_argument("-o", "--output", type=Path,
                    default=Path("logbook_extracted.xlsx"),
                    help="Output Excel path  (default: logbook_extracted.xlsx)")
    ap.add_argument("-q", "--quiet", action="store_true",
                    help="Suppress progress logs")
    args = ap.parse_args()

    global VERBOSE
    VERBOSE = not args.quiet

    if not os.getenv("NVIDIA_API_KEY", "").strip():
        print("ERROR: NVIDIA_API_KEY missing in .env (C:\\Nipuna\\TEST\\.env).", file=sys.stderr)
        sys.exit(1)

    all_tables: Dict[str, List[Dict]] = {}
    for idx, img_path in enumerate(args.images):
        if not img_path.exists():
            print(f"ERROR: {img_path} not found", file=sys.stderr)
            sys.exit(1)
        log(f"\n{'=' * 60}")
        log(f"  [{idx+1}/{len(args.images)}]  {img_path.name}")
        log(f"{'=' * 60}")
        left_img, right_img = split_halves(img_path)
        for side, pil_img, sheet_suffix in [
            ("left",  left_img,  "LeftTable"),
            ("right", right_img, "RightTable"),
        ]:
            try:
                rows = extract_half(pil_img, side)
            except RuntimeError as e:
                log(f"  !! {side} FAILED: {e}")
                rows = []
            sheet_name = f"P{idx+1}_{sheet_suffix}" if len(args.images) > 1 else sheet_suffix
            all_tables[sheet_name] = rows
            log(f"  → {sheet_name}: {len(rows)} rows")

    total_rows = sum(len(r) for r in all_tables.values())
    write_excel(all_tables, args.output)
    print(f"Done — {args.output}  ({total_rows} rows across {len(all_tables)} sheets)")


if __name__ == "__main__":
    main()
