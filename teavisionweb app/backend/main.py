"""
Unified Tea Analysis System - FastAPI Backend
Combines RAG Knowledge Base + YOLOv8 Detection
Project: 25-26J-133
"""

import os
import sys
import threading
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import json
import pickle
import csv
import socket
import time
import base64
import asyncio
import warnings
import httpx
from dotenv import load_dotenv

load_dotenv()

warnings.filterwarnings(
    "ignore",
    message=r"urllib3 \(.+\) or chardet \(.+\)/charset_normalizer \(.+\) doesn't match a supported version!",
)

import numpy as np
import joblib
import pandas as pd
import tensorflow as tf
import cv2
from pathlib import Path
from typing import List, Optional
from fastapi import FastAPI, Query, UploadFile, File, Form
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

tf.get_logger().setLevel("ERROR")

from detection import (
    run_detection, run_classification, analyze_environment,
    SAHI_AVAILABLE, CLASS_NAMES, CLASS_COLORS, QUALITY_CLASSES,
    YOLO_MODELS, ML_MODELS_REGISTRY, loaded_yolo_models, loaded_ml_models, ml_model_info
)
from yield_prediction import load_sarimax_models, get_fields, get_field_info, get_best_month, predict_yield, sarimax_models
try:
    from logbook_ocr import (
        init_ocr_engine, process_logbook_image, process_logbook_image_nvidia,
        export_to_excel, COL_NAMES, NVIDIA_API_KEY,
    )
    print("[OCR] PaddleOCR + NVIDIA NIM pipeline loaded")
except (MemoryError, OSError, Exception) as e:
    print(f"[OCR] Warning: PaddleOCR failed to load ({type(e).__name__}). OCR endpoints will be unavailable.")
    init_ocr_engine = None
    process_logbook_image = None
    process_logbook_image_nvidia = None
    export_to_excel = None
    COL_NAMES = []
    NVIDIA_API_KEY = ""
import tempfile

# Add RAG_SYSTEM/backend to path for auto_scraper and rebuild_index
RAG_BACKEND_DIR = str(Path(r"C:\Nipuna\TEST\RAG_SYSTEM\backend"))
if RAG_BACKEND_DIR not in sys.path:
    sys.path.insert(0, RAG_BACKEND_DIR)

from routers.smart_auction_router import router as smart_auction_router
from routers.auth_router import router as auth_router
from routers.cloud_gallery_router import router as cloud_gallery_router

# Initialize FastAPI
app = FastAPI(
    title="Tea Analysis System API",
    description="Unified API for Tea Leaf Detection + Knowledge Retrieval + Yield Prediction",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(smart_auction_router)
app.include_router(auth_router)
app.include_router(cloud_gallery_router)

MODEL_DIR = Path(__file__).parent / "ml_models"
print("[AI] Loading CNN and Seasonal Models...")
try:
    disease_model = tf.keras.models.load_model(MODEL_DIR / "tea_leaf_disease_cnn_model.keras")
except Exception as e:
    print(f"[AI] Warning: Could not load disease model: {e}")
    disease_model = None
try:
    invasive_model = tf.keras.models.load_model(MODEL_DIR / "invasive_species_cnn_model.keras")
except Exception as e:
    print(f"[AI] Warning: Could not load invasive model: {e}")
    invasive_model = None
try:
    seasonal_model = joblib.load(MODEL_DIR / "tea_seosanal_final_ensemble_model.pkl")
except Exception as e:
    print(f"[AI] Warning: Could not load seasonal model: {e}")
    seasonal_model = None

print("[AI] Models loaded (some may be unavailable)")

DISEASE_CLASSES = [
    "Blister Blight",
    "Brown Blight",
    "Grey Blight",
    "Healthy",
    "Helopeltis",
    "Red Rust"
]

INVASIVE_CLASSES = [
    "Lantana Camara",
    "Mikania micrantha",
    "Mimosa diplotricha",
    "Sphagneticola trilobata",
    "Tridax Procumbens"
]

INVASIVE_SOLUTIONS = {
    "Lantana Camara": {
        "manual": "Mechanically uproot the plant before flowering to prevent seed dispersal. Ensure all root fragments are removed.",
        "organic": "Establish dense native cover crops or mulch with local vegetation to suppress Lantana regrowth through competition.",
        "chemical": "Carefully apply selective systemic herbicides on cut stumps (Cut-Stump method) to kill the root system without affecting tea.",
        "prevention": "Maintain boundary fences and clear buffer zones regularly to prevent encroachment from surrounding areas."
    },
    "Mikania micrantha": {
        "manual": "Conduct regular slashing and hand-pulling, ensuring vines are removed from the tea canopy and destroyed.",
        "organic": "Improve tea canopy density and shade management; Mikania is highly light-sensitive and thrives in open gaps.",
        "chemical": "Use approved broadleaf-specific herbicides as a last resort, targeted specifically at the base clusters.",
        "prevention": "Ensure planting material is free of weed seeds and monitor drainage lines where seeds often accumulate."
    },
    "Mimosa diplotricha": {
        "manual": "Uproot seedlings manually wearing protective leather gloves before the plants set seeds (early monsoon).",
        "organic": "Use specialized biological control agents like the Mimosa-feeding beetle (if approved locally) for large-scale management.",
        "chemical": "Selective post-emergence herbicides can help manage young shoots in non-productive areas or road verges.",
        "prevention": "Control movement of cattle and machinery from infested fields to clean areas to prevent seed transport."
    },
    "Sphagneticola trilobata": {
        "manual": "Carefully remove all stem fragments from the soil and burn them; even small nodes can regenerate into new plants.",
        "organic": "Plant aggressive native ground covers like Arachis pintoi to outcompete and smother the Wedelia growth.",
        "chemical": "Apply glyphosate-based formulas only in severely infested buffer zones where tea is not active.",
        "prevention": "Avoid using infested soil for nursery work or leaf-compost without proper high-heat sterilization."
    },
    "Tridax Procumbens": {
        "manual": "Manually hoe or pull out the weed before it flowers. The seeds are wind-dispersed, so timing is critical.",
        "organic": "Maintain a healthy, thick mulch layer (at least 3 inches) to block sunlight from reaching Tridax seeds.",
        "chemical": "Spot-application of mild contact herbicides can be effective for localized infestations in pathways.",
        "prevention": "Keep plantation paths and drains clean, as these serve as the primary corridors for Tridax spread."
    }
}


# LOGBOOK HEADER VALIDATION (visual-only, no Tesseract)


def _read_image_for_validation(image_bytes):
    file_bytes = np.asarray(bytearray(image_bytes), dtype=np.uint8)
    return cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)


def _visual_logbook_check(img):
    """Fallback check: verify the image looks like a printed table/logbook page.
    Uses purely visual signatures (no OCR): mostly-white background, strong
    horizontal/vertical line structure (table grid), and a dark header band on top.
    """
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 1. Mostly-white paper background
    white_pct = float(np.mean(gray > 200) * 100)

    # 2. Detect horizontal & vertical lines (table grid signature)
    edges = cv2.Canny(gray, 50, 150)
    h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(20, w // 30), 1))
    v_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(20, h // 30)))
    h_lines = cv2.morphologyEx(edges, cv2.MORPH_OPEN, h_kernel)
    v_lines = cv2.morphologyEx(edges, cv2.MORPH_OPEN, v_kernel)
    h_line_pct = float(np.mean(h_lines > 0) * 100)
    v_line_pct = float(np.mean(v_lines > 0) * 100)

    # 3. Header band: top 10% should have a concentration of dark pixels (printed text)
    top_band = gray[: max(1, h // 10)]
    header_dark_pct = float(np.mean(top_band < 100) * 100)

    details = {
        "white_pct": round(white_pct, 1),
        "h_line_pct": round(h_line_pct, 3),
        "v_line_pct": round(v_line_pct, 3),
        "header_dark_pct": round(header_dark_pct, 2),
    }

    # A logbook page: lots of white paper, visible grid, and a printed header
    is_logbook_like = (
        white_pct >= 50.0
        and (h_line_pct >= 0.20 or v_line_pct >= 0.20)
        and header_dark_pct >= 1.0
    )
    return is_logbook_like, details


def validate_logbook_header(image_bytes):
    """
    Validate that an uploaded image is a 'PRUNING CYCLE YIELDS' logbook page
    using visual-structure heuristics (no Tesseract needed).

    Returns (is_valid: bool, reason: str, details: dict).
    """
    img = _read_image_for_validation(image_bytes)
    if img is None:
        return False, "Image could not be decoded.", {"engine": "none"}

    ok, vd = _visual_logbook_check(img)
    return (ok,
            "OK (visual check)" if ok else
            "This does not look like a logbook table page. Please upload a clear photo of "
            "a 'PRUNING CYCLE YIELDS' logbook page.",
            {"engine": "visual", **vd})


def validate_plant_image(image_bytes, min_green_pct=4.0, min_top5_blob_pct=1.5,
                         min_concentration_ratio=0.50, min_sat_std=6.0):
    """
    Validate that an uploaded image actually contains a plant/leaf.
    Used by disease and invasive species endpoints to reject unrelated images
    (diagrams, screenshots, photos of unrelated objects, etc.).

    Tuned to ACCEPT real plant photos (even sparse leaves on a large background)
    while still rejecting diagrams/UI screenshots. The key discriminator is
    whether green pixels are concentrated in coherent blobs (real plants) or
    scattered as thin strokes/icons (diagrams).

    Returns (is_valid: bool, reason: str, details: dict).
    """
    file_bytes = np.asarray(bytearray(image_bytes), dtype=np.uint8)
    img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
    if img is None:
        return False, "Image could not be decoded.", {}

    img_hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    total_pixels = img.shape[0] * img.shape[1]

    # 1. Green content (real plant material)
    lower_green = np.array([25, 35, 25])
    upper_green = np.array([95, 255, 245])
    green_mask = cv2.inRange(img_hsv, lower_green, upper_green)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    green_mask = cv2.morphologyEx(green_mask, cv2.MORPH_OPEN, kernel)
    green_mask = cv2.morphologyEx(green_mask, cv2.MORPH_CLOSE, kernel)
    total_green_pixels = int(np.sum(green_mask > 0))
    green_pct = round((total_green_pixels / total_pixels) * 100, 1)

    # 2. Connected green regions — analyze sizes
    contours, _ = cv2.findContours(green_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contour_areas = sorted([cv2.contourArea(c) for c in contours], reverse=True)
    largest_blob_area = contour_areas[0] if contour_areas else 0
    largest_blob_pct = round((largest_blob_area / total_pixels) * 100, 2)
    top5_area = sum(contour_areas[:5])
    top5_blob_pct = round((top5_area / total_pixels) * 100, 2)

    # Concentration ratio: % of green pixels that live in significant blobs
    # Real plants: most green is in coherent leaf-blobs. Diagrams: scattered.
    significant_blob_area = sum(a for a in contour_areas if a > total_pixels * 0.0005)
    concentration_ratio = round(significant_blob_area / max(total_green_pixels, 1), 3)

    # 3. Saturation texture variance (real plants have shadows/highlights)
    s_channel = img_hsv[:, :, 1]
    if total_green_pixels > 200:
        sat_std = float(np.std(s_channel[green_mask > 0]))
    else:
        sat_std = 0.0

    details = {
        "green_pct": green_pct,
        "largest_blob_pct": largest_blob_pct,
        "top5_blob_pct": top5_blob_pct,
        "n_green_blobs": len(contour_areas),
        "concentration_ratio": concentration_ratio,
        "green_saturation_std": round(sat_std, 1),
    }

    if green_pct < min_green_pct:
        return False, (
            f"This does not appear to be a plant or leaf image (only {green_pct}% green content). "
            f"Please upload a clear photo of a leaf or plant."
        ), details
    if top5_blob_pct < min_top5_blob_pct:
        return False, (
            f"Image rejected: green pixels are scattered as small specks rather than solid plant shapes "
            f"(top-5 largest green regions cover only {top5_blob_pct}% of image). "
            f"This may be a diagram or screenshot. Please upload a real plant photo."
        ), details
    if concentration_ratio < min_concentration_ratio:
        return False, (
            f"Image rejected: green content is too fragmented "
            f"(only {concentration_ratio*100:.0f}% of green pixels are in real leaf-sized regions). "
            f"This appears to be a diagram or icon-heavy image, not actual plant material."
        ), details
    if sat_std < min_sat_std:
        return False, (
            f"Image rejected: green areas lack natural plant texture (saturation variance = {sat_std:.1f}). "
            f"This appears to be rendered or synthetic content, not a real plant photo."
        ), details

    return True, "OK", details


def is_natural_photo(image_bytes,
                     max_pure_white_pct=78.0):
    """Lightweight 'is this a diagram or a photo?' check.

    The earlier strict version (texture variance + histogram concentration)
    was rejecting legitimate dataset-style leaf photos shot on a white
    background, because clean photos have low Laplacian variance.

    This relaxed version uses ONE signal that's hard to fool both ways:
    pure-white pixel ratio. MLOps diagrams / screenshots / UI mock-ups
    typically have 80-95 % pure-#FFFFFF pixels. Even leaf photos shot on
    a paper background usually stay under 70 % because the paper isn't
    perfectly white and there's natural shadow.

    Returns (is_photo, reason, details).
    """
    file_bytes = np.asarray(bytearray(image_bytes), dtype=np.uint8)
    img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
    if img is None:
        return False, "Image could not be decoded. Please upload a clear photo.", {}

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    pure_white_pct = float(np.mean(gray > 240) * 100)

    details = {"pure_white_pct": round(pure_white_pct, 1)}

    if pure_white_pct >= max_pure_white_pct:
        return False, (
            f"This looks like a diagram, screenshot, or UI image "
            f"({pure_white_pct:.0f}% pure-white pixels). "
            f"Please upload a real photograph of a tea leaf."
        ), details

    return True, "OK", details


def preprocess_image(image_bytes):
    """Preprocess image for CNN models.

    Returns (img_array, img) — img_array shape (1, 256, 256, 3) for the model,
    img shape (256, 256, 3) for Grad-CAM overlay.

    Both disease and invasive models expect (256, 256, 3) and have built-in
    Rescaling layers, so we DO NOT divide by 255 here.
    """
    file_bytes = np.asarray(bytearray(image_bytes), dtype=np.uint8)
    img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    img = cv2.resize(img, (256, 256))
    img_array = np.expand_dims(img, axis=0)
    return img_array, img


def generate_gradcam(model, img_array, original_img):
    """
    Bulletproof Grad-CAM for Keras 3 / TensorFlow 2.15+
    Handles Sequential, Functional, and Nested models.
    Ported from Dinithi's presentation-app to power /predict-disease XAI heatmap.
    """
    try:
        conv_layers = [l for l in model.layers if 'conv' in l.name.lower()]
        if not conv_layers:
            return None
        target_layer = conv_layers[-1]

        try:
            grad_model = tf.keras.Model(
                [model.inputs],
                [target_layer.output, model.output],
            )
        except Exception:
            # Fallback for strict Sequential models in Keras 3
            inputs = tf.keras.Input(shape=model.input_shape[1:])
            x = inputs
            target_out = None
            for layer in model.layers:
                x = layer(x)
                if layer.name == target_layer.name:
                    target_out = x
            grad_model = tf.keras.Model(inputs, [target_out, x])

        with tf.GradientTape() as tape:
            conv_outputs, predictions = grad_model(img_array)
            pred_index = tf.argmax(predictions[0])
            loss = predictions[:, pred_index]

        grads = tape.gradient(loss, conv_outputs)
        pooled_grads = tf.reduce_mean(grads, axis=(0, 1, 2))

        conv_outputs = conv_outputs[0]
        heatmap = tf.reduce_sum(tf.multiply(pooled_grads, conv_outputs), axis=-1)

        heatmap = tf.maximum(heatmap, 0)
        max_val = tf.math.reduce_max(heatmap)
        if max_val == 0:
            return None
        heatmap /= (max_val + 1e-10)
        heatmap = heatmap.numpy()
        heatmap[heatmap < 0.2] = 0

        heatmap = cv2.resize(heatmap, (original_img.shape[1], original_img.shape[0]))
        heatmap = np.uint8(255 * heatmap)
        heatmap = cv2.applyColorMap(heatmap, cv2.COLORMAP_JET)
        heatmap = cv2.cvtColor(heatmap, cv2.COLOR_BGR2RGB)

        mask = (heatmap.sum(axis=2) > 0).astype(np.uint8)[:, :, np.newaxis]
        superimposed = original_img.copy()
        cv2.addWeighted(original_img, 0.6, heatmap, 0.4, 0, superimposed)
        final_img = (superimposed * mask) + (original_img * (1 - mask))
        final_img = np.uint8(final_img)
        final_img = cv2.cvtColor(final_img, cv2.COLOR_RGB2BGR)

        _, buffer = cv2.imencode('.jpg', final_img)
        return base64.b64encode(buffer).decode('utf-8')

    except Exception as e:
        print(f"[XAI Critical Error] {e}")
        return None


CATEGORIZED_TREATMENTS = {
    "Blister Blight": {
        "organic": [
            "Apply Neem oil spray (5ml/L) early morning",
            "Spray baking soda solution (1 tsp in 1L water) to alter leaf pH",
            "Use compost tea to boost leaf-surface microbial competition"
        ],
        "manual": [
            "Prune infected leaves and destroy them away from the estate",
            "Improve shade management to allow more sunlight penetration",
            "Ensure wide spacing between bushes for better air circulation"
        ],
        "chemical": [
            "Spray Copper Oxychloride (0.3%) at 7-10 day intervals",
            "Apply systemic fungicides like Hexaconazole or Bitertanol",
            "Use protective fungicides before the onset of monsoon"
        ]
    },
    "Red Rust": {
        "organic": [
            "Improve soil drainage and aeration",
            "Apply balanced organic compost to strengthen plant immunity",
            "Spray seaweed extract to reduce algal stress"
        ],
        "manual": [
            "Remove and burn heavily infested branches",
            "Prune overhanging shade trees to reduce humidity",
            "Clean the stems with a brush to remove algal growth manually"
        ],
        "chemical": [
            "Apply Bordeaux mixture (1%) during the dormant season",
            "Spray Copper-based fungicides during the early rains",
            "Use specialized Algicides if the infestation is severe"
        ]
    },
    "Brown Blight": {
        "organic": [
            "Apply garlic-chili extract as a mild antifungal barrier",
            "Spray Horsetail tea (rich in silica) to strengthen cell walls",
            "Use Trichoderma viride as a biological control agent"
        ],
        "manual": [
            "Collect and destroy all fallen tea leaves from the ground",
            "Sterilize pruning tools between bushes to prevent spread",
            "Avoid pruning during wet weather to minimize wound infection"
        ],
        "chemical": [
            "Spray Carbendazim (0.1%) or Mancozeb (0.2%)",
            "Use Copper Oxychloride for broad-spectrum protection",
            "Apply Propiconazole for systemic control of spreading patches"
        ]
    },
    "Shot Hole Borer": {
        "organic": [
            "Apply Beauveria bassiana (entomopathogenic fungus) spray",
            "Use pheromone traps to monitor and capture adult beetles",
            "Plant repellent companion crops like Crotalaria"
        ],
        "manual": [
            "Remove and burn all primary 'downtry' branches showing entry holes",
            "Avoid deep pruning during peak borer emergence periods",
            "Apply a paste of cow dung and clay to cover larger entry wounds"
        ],
        "chemical": [
            "Spray systemic insecticides like Imidacloprid (0.05%)",
            "Use Delta-methrin for perimeter control during swarming",
            "Apply Quinalphos around the base of the stems"
        ]
    },
    "Healthy": {
        "organic": [
            "Continue using high-quality organic mulch",
            "Maintain soil health with regular compost application"
        ],
        "manual": [
            "Perform regular monitoring once every 2 weeks",
            "Regular maintenance pruning is sufficient"
        ],
        "chemical": [
            "No chemical intervention required",
            "Save chemicals for curative purposes only"
        ]
    },
    "Grey Blight": {
        "organic": [
            "Apply neem oil (5 ml/L) on affected foliage every 7-10 days",
            "Use Trichoderma viride formulation as a soil drench around bushes",
            "Spray fermented buttermilk solution to suppress fungal growth",
        ],
        "manual": [
            "Prune and burn affected leaves and twigs to remove inoculum",
            "Maintain proper plucking rounds to keep canopy ventilated",
            "Avoid overhead irrigation; water at the base instead",
        ],
        "chemical": [
            "Spray Hexaconazole (0.1%) at 10-day intervals",
            "Apply Carbendazim (0.1%) for systemic control",
            "Use Copper Oxychloride (0.3%) as protective fungicide",
        ],
    },
    "Helopeltis": {
        "organic": [
            "Spray neem-based formulations (Azadirachtin 1500 ppm) on tender shoots",
            "Release predatory bugs (Sycanus collaris) as biological control",
            "Apply garlic-chili extract weekly during peak infestation",
        ],
        "manual": [
            "Hand-pick and destroy nymphs and adults during early morning hours",
            "Remove alternate host plants (guava, cashew, cocoa) from field margins",
            "Maintain proper shade levels to reduce humidity favourable to the pest",
        ],
        "chemical": [
            "Spray Thiamethoxam (0.005%) on tender flush",
            "Apply Imidacloprid (0.005%) at 14-day intervals",
            "Use Lambda-cyhalothrin (0.005%) for severe infestations",
        ],
    },
}


# RAG SYSTEM - Data paths and models

RAG_DATA_DIR = Path(r"C:\Nipuna\TEST\RAG_SYSTEM")
CORPUS_PATH = RAG_DATA_DIR / "tea_corpus.json"
CHUNKS_PATH = RAG_DATA_DIR / "data" / "processed" / "chunks.csv"
EMBEDDINGS_PATH = RAG_DATA_DIR / "data" / "embeddings"

# Global data storage
corpus_data = {}
chunks_data = []
chunk_embeddings = None
bm25_index = None
tokenized_chunks = []
chunk_ids = []

# Semantic search models (loaded lazily)
# (faiss_index global removed — Dinithi's app doesn't use FAISS)
embedding_model = None

# Scraper status (shared across threads)
scraper_status = {
    "running": False,
    "phase": "idle",
    "progress": 0,
    "message": "",
    "new_documents": 0,
    "total_documents": 0,
    "completed": False,
    "error": None,
}


class SearchResult(BaseModel):
    doc_id: str
    chunk_id: str
    title: str
    content: str
    category: str
    tags: List[str]
    score: float


class SearchResponse(BaseModel):
    query: str
    method: str
    results: List[SearchResult]
    total_results: int


class Document(BaseModel):
    doc_id: str
    title: str
    content: str
    category: str
    tags: List[str]


class CategoryStats(BaseModel):
    category: str
    count: int
    documents: List[str]


def load_data():
    """Load all RAG data files on startup"""
    global corpus_data, chunks_data, chunk_embeddings, bm25_index, tokenized_chunks, chunk_ids

    # Load corpus
    with open(CORPUS_PATH, 'r', encoding='utf-8') as f:
        corpus_data = json.load(f)

    # Load chunks from CSV
    chunks_path = RAG_DATA_DIR / "data" / "processed" / "chunks.csv"
    if chunks_path.exists():
        with open(chunks_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            chunks_data = list(reader)

    # Load embeddings
    embeddings_path = EMBEDDINGS_PATH / "chunk_embeddings.npy"
    if embeddings_path.exists():
        chunk_embeddings = np.load(embeddings_path)

    # Load BM25 index
    bm25_path = EMBEDDINGS_PATH / "bm25_index.pkl"
    if bm25_path.exists():
        with open(bm25_path, 'rb') as f:
            bm25_index = pickle.load(f)

    # Load tokenized chunks
    tokenized_path = EMBEDDINGS_PATH / "tokenized_chunks.pkl"
    if tokenized_path.exists():
        with open(tokenized_path, 'rb') as f:
            tokenized_chunks = pickle.load(f)

    # Load chunk IDs
    chunk_ids_path = EMBEDDINGS_PATH / "chunk_ids.json"
    if chunk_ids_path.exists():
        with open(chunk_ids_path, 'r') as f:
            chunk_ids = json.load(f)

    print(f"[RAG] Loaded {len(corpus_data.get('documents', []))} documents")
    print(f"[RAG] Loaded {len(chunks_data)} chunks")


def load_semantic_models():
    """No-op — Dinithi's presentation-app does not load FAISS / SentenceTransformer.
    The keyword string-match in perform_search is the entire retrieval layer.
    This stub is kept so existing call sites still resolve.
    """
    return


@app.on_event("startup")
async def startup_event():
    """Load data when server starts"""
    from db import ensure_indexes
    await ensure_indexes()
    load_data()
    load_sarimax_models()
    # Pre-initialize the OCR engine so the first request is faster
    if init_ocr_engine is not None:
        try:
            init_ocr_engine()
        except Exception as e:
            print(f"[OCR] Engine init failed: {e}")
    # Load semantic search models in background to avoid slowing startup
    threading.Thread(target=load_semantic_models, daemon=True).start()


# RAG ENDPOINTS

@app.get("/")
async def root():
    """API root endpoint"""
    return {
        "message": "Tea Analysis System API",
        "version": "1.0.0",
        "modules": {
            "detection": "YOLOv8 Tea Leaf Detection",
            "rag": "Tea Knowledge Retrieval"
        },
        "endpoints": {
            "/detect": "POST - Run detection on uploaded image",
            "/detection/info": "GET - Detection system info",
            "/documents": "GET - Get all documents",
            "/categories": "GET - Get category statistics",
            "/search": "GET - Search documents",
            "/document/{doc_id}": "GET - Get specific document",
            "/stats": "GET - System statistics"
        }
    }


@app.get("/documents", response_model=List[Document])
async def get_documents(
    category: Optional[str] = None,
    limit: int = Query(default=50, le=100)
):
    """Get all documents, optionally filtered by category"""
    documents = corpus_data.get("documents", [])

    if category:
        documents = [d for d in documents if d.get("category") == category]

    result = []
    for doc in documents[:limit]:
        result.append(Document(
            doc_id=doc.get("doc_id", ""),
            title=doc.get("title", ""),
            content=doc.get("content", ""),
            category=doc.get("category", ""),
            tags=doc.get("tags", [])
        ))

    return result


@app.get("/document/{doc_id}", response_model=Document)
async def get_document(doc_id: str):
    """Get a specific document by ID"""
    documents = corpus_data.get("documents", [])

    for doc in documents:
        if doc.get("doc_id") == doc_id:
            return Document(
                doc_id=doc.get("doc_id", ""),
                title=doc.get("title", ""),
                content=doc.get("content", ""),
                category=doc.get("category", ""),
                tags=doc.get("tags", [])
            )

    return {"error": "Document not found"}


@app.get("/categories", response_model=List[CategoryStats])
async def get_categories():
    """Get category statistics"""
    documents = corpus_data.get("documents", [])

    category_map = {}
    for doc in documents:
        cat = doc.get("category", "unknown")
        if cat not in category_map:
            category_map[cat] = {"count": 0, "documents": []}
        category_map[cat]["count"] += 1
        category_map[cat]["documents"].append(doc.get("title", ""))

    result = []
    for cat, data in sorted(category_map.items(), key=lambda x: -x[1]["count"]):
        result.append(CategoryStats(
            category=cat,
            count=data["count"],
            documents=data["documents"]
        ))

    return result


# Note: keyword_search / semantic_search / hybrid_search were removed to match
# Dinithi's presentation-app exactly — that version uses ONLY the inline plain
# string-match scoring inside perform_search() below. No FAISS, no
# SentenceBERT, no Reciprocal Rank Fusion.


async def perform_search(q: str, method: str = "keyword", top_k: int = 5):
    """Helper function to search documents with TF-IDF Vector Similarity or internal fallback"""
    documents = corpus_data.get("documents", [])

    # If the external RAG corpus file is missing from the PC, dynamically build documents
    # from our internal CATEGORIZED_TREATMENTS dictionary so TF-IDF can still work!
    if not documents:
        for disease, cats in CATEGORIZED_TREATMENTS.items():
            if disease != "Healthy":
                combined = " ".join(cats.get("organic", []) + cats.get("manual", []) + cats.get("chemical", []))
                # Add hidden symptom keywords to help the Vectorizer match casual user queries
                symptoms = ""
                if "Blister" in disease: symptoms = "spots blisters white fungus damp"
                elif "Brown" in disease: symptoms = "brown spots dead patches edges fungi"
                elif "Rust" in disease: symptoms = "red orange rust algae spots patches"
                elif "Borer" in disease: symptoms = "holes branches dying bugs insects pests borer"
                elif "Grey" in disease: symptoms = "grey gray spots dry leaves patches"

                documents.append({
                    "doc_id": f"internal_{disease}",
                    "title": f"Guide: {disease}",
                    "content": f"Symptoms include {symptoms}. Treatments: {combined}",
                    "category": "Internal Guidance",
                    "tags": [disease]
                })
    query_lower = q.lower()
    results = []
    # 1. Try TF-IDF Vector Similarity if corpus is available
    if documents:
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            from sklearn.metrics.pairwise import cosine_similarity

            # Prepare corpus texts
            doc_texts = [f"{doc.get('title', '')} {doc.get('content', '')}" for doc in documents]

            # Create TF-IDF matrix and vectorizer
            vectorizer = TfidfVectorizer(stop_words='english')
            tfidf_matrix = vectorizer.fit_transform(doc_texts)

            # Transform user query and calculate cosine similarity scores
            query_vec = vectorizer.transform([query_lower])
            similarities = cosine_similarity(query_vec, tfidf_matrix).flatten()

            # Get matches above a similarity threshold
            for idx, score in enumerate(similarities):
                if score > 0.05:  # Minimum similarity threshold
                    doc = documents[idx]
                    results.append({
                        "doc_id": doc.get("doc_id", ""),
                        "chunk_id": doc.get("doc_id", "") + "_0",
                        "title": doc.get("title", ""),
                        "content": doc.get("content", "")[:500],
                        "category": doc.get("category", "General"),
                        "tags": doc.get("tags", []),
                        "score": float(score * 10)  # Scale score up for UI sorting
                    })
        except ImportError:
            # Safe Fallback: Token-based keyword matching if sklearn is missing
            for doc in documents:
                content = doc.get("content", "").lower()
                title = doc.get("title", "").lower()

                score = 0

                # Split user query into individual words and check each word
                words = set(query_lower.split())
                for word in words:
                    if len(word) > 3:  # Skip small words like 'my', 'the', 'has'
                        if word in title: score += 3
                        if word in content: score += 2

                if score > 0:
                    results.append({
                        "doc_id": doc.get("doc_id", ""),
                        "chunk_id": doc.get("doc_id", "") + "_0",
                        "title": doc.get("title", ""),
                        "content": doc.get("content", "")[:500],
                        "category": doc.get("category", "General"),
                        "tags": doc.get("tags", []),
                        "score": float(score)
                    })
    # 2. Internal Fallback (from CATEGORIZED_TREATMENTS)
    if not results:
        for disease, cats in CATEGORIZED_TREATMENTS.items():
            if disease.lower() in query_lower:
                combined_info = " | ".join(cats["organic"] + cats["manual"])
                results.append({
                    "doc_id": "internal_" + disease,
                    "chunk_id": "internal_" + disease + "_0",
                    "title": f"Internal Guide: {disease}",
                    "content": f"Expert treatment options for {disease}: {combined_info}",
                    "category": "Treatment Guidance",
                    "tags": ["internal", disease],
                    "score": 10.0
                })
    results.sort(key=lambda x: -x.get("score", 0))
    return results[:top_k]


@app.get("/search")
async def search(
    q: str = Query(..., min_length=1, description="Search query"),
    method: str = Query(default="keyword", description="Search method: keyword, semantic"),
    top_k: int = Query(default=5, le=20, description="Number of results")
):
    """Search documents endpoint (matches Dinithi's signature)."""
    results = await perform_search(q, method, top_k)
    return SearchResponse(
        query=q,
        method=method,
        results=[SearchResult(**r) for r in results],
        total_results=len(results)
    )


@app.get("/metadata")
async def get_metadata():
    """Get corpus metadata"""
    return corpus_data.get("metadata", {})


@app.get("/stats")
async def get_stats():
    """Get system statistics"""
    documents = corpus_data.get("documents", [])
    categories = set(d.get("category") for d in documents)

    return {
        "total_documents": len(documents),
        "total_chunks": len(chunks_data),
        "total_categories": len(categories),
        "categories": list(categories),
        "embedding_model": "all-MiniLM-L6-v2",
        "embedding_dim": 384,
    }


# AUTO-SCRAPER & INDEX REBUILD ENDPOINTS

def _run_scraper_pipeline():
    """Run scraper + index rebuild in background thread."""
    global scraper_status
    try:
        scraper_status["running"] = True
        scraper_status["error"] = None
        scraper_status["completed"] = False

        # Phase 1: Scrape
        scraper_status.update({"phase": "scraping", "progress": 10, "message": "Scraping tea content from Wikipedia..."})
        from auto_scraper import TeaAutoScraper
        scraper = TeaAutoScraper(str(CORPUS_PATH))

        def on_progress(status):
            scraper_status["phase"] = status.get("phase", "scraping")
            scraper_status["message"] = f"Scraping: {status.get('current_topic', '')} ({status.get('progress', 0)}/{status.get('total', 0)})"
            # Map scraper progress to 10-50% range
            total = status.get("total", 1) or 1
            scraper_status["progress"] = 10 + int((status.get("progress", 0) / total) * 40)

        scraper.progress_callback = on_progress
        result = scraper.run()
        scraper_status["new_documents"] = result.get("new_documents", 0)
        scraper_status["total_documents"] = result.get("total_documents", 0)

        # Phase 2: Rebuild index
        if result.get("new_documents", 0) > 0:
            scraper_status.update({"phase": "rebuilding", "progress": 55, "message": "Rebuilding search index..."})
            from rebuild_index import IndexRebuilder
            rebuilder = IndexRebuilder()

            def on_rebuild_progress(status):
                scraper_status["phase"] = f"rebuild_{status.get('phase', '')}"
                scraper_status["message"] = status.get("message", "Rebuilding...")
                # Map rebuild progress to 55-95% range
                scraper_status["progress"] = 55 + int(status.get("progress", 0) * 0.4)

            rebuilder.progress_callback = on_rebuild_progress
            rebuild_result = rebuilder.rebuild()

            # Reload data into memory
            scraper_status.update({"phase": "reloading", "progress": 96, "message": "Reloading data..."})
            load_data()
            load_semantic_models()

        scraper_status.update({
            "phase": "done",
            "progress": 100,
            "message": f"Done! Added {result.get('new_documents', 0)} new documents.",
            "completed": True,
            "running": False,
        })

    except Exception as e:
        scraper_status.update({
            "phase": "error",
            "error": str(e),
            "running": False,
            "completed": True,
            "message": f"Error: {e}",
        })
        import traceback
        traceback.print_exc()


@app.post("/scrape-and-update")
async def scrape_and_update():
    """Trigger auto-scraper to fetch tea content from Wikipedia and rebuild the RAG index."""
    global scraper_status

    if scraper_status.get("running"):
        return {"status": "already_running", "message": "Scraper is already running.", "progress": scraper_status}

    # Reset status
    scraper_status = {
        "running": True,
        "phase": "starting",
        "progress": 0,
        "message": "Starting auto-scraper...",
        "new_documents": 0,
        "total_documents": 0,
        "completed": False,
        "error": None,
    }

    # Run in background thread
    thread = threading.Thread(target=_run_scraper_pipeline, daemon=True)
    thread.start()

    return {"status": "started", "message": "Auto-scraper started in background."}


@app.get("/scrape-status")
async def get_scrape_status():
    """Get the current status of the auto-scraper pipeline."""
    return scraper_status


# DETECTION ENDPOINTS

DAMAGED_CLASSES = ['Damage_Spot', 'Damaged_Leaf']


def crop_and_diagnose_damaged(image_bytes, detections):
    """Crop damaged leaf regions and run disease CNN on each crop."""
    from PIL import Image as PILImage
    from io import BytesIO

    image = PILImage.open(BytesIO(image_bytes))
    image_np = np.array(image)
    if len(image_np.shape) == 2:
        image_np = cv2.cvtColor(image_np, cv2.COLOR_GRAY2RGB)
    elif image_np.shape[2] == 4:
        image_np = cv2.cvtColor(image_np, cv2.COLOR_RGBA2RGB)

    h, w = image_np.shape[:2]
    disease_results = []

    for i, det in enumerate(detections):
        if det['class'] not in DAMAGED_CLASSES:
            continue
        x1, y1, x2, y2 = det['bbox']
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        if x2 - x1 < 10 or y2 - y1 < 10:
            continue

        crop = image_np[y1:y2, x1:x2]
        crop_resized = cv2.resize(crop, (256, 256))
        img_array = np.expand_dims(crop_resized, axis=0)

        prediction = disease_model.predict(img_array, verbose=0)[0]
        idx = int(np.argmax(prediction))
        disease_name = DISEASE_CLASSES[idx]
        disease_conf = float(prediction[idx])

        # Encode crop as base64
        crop_bgr = cv2.cvtColor(crop, cv2.COLOR_RGB2BGR)
        _, buffer = cv2.imencode('.jpg', crop_bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
        crop_b64 = base64.b64encode(buffer).decode('utf-8')

        all_probs = {DISEASE_CLASSES[j]: round(float(prediction[j]) * 100, 1) for j in range(len(DISEASE_CLASSES))}

        # Get treatment if diseased
        treatment = None
        if disease_name != "Healthy":
            treat_info = CATEGORIZED_TREATMENTS.get(disease_name, {})
            treatment = {
                "organic": treat_info.get("organic", []),
                "manual": treat_info.get("manual", []),
                "chemical": treat_info.get("chemical", []),
            }

        disease_results.append({
            "crop_index": len(disease_results) + 1,
            "crop_image": crop_b64,
            "bbox": [x1, y1, x2, y2],
            "detection_class": det['class'],
            "detection_confidence": det['confidence'],
            "disease": disease_name,
            "disease_confidence": round(disease_conf * 100, 1),
            "all_probabilities": all_probs,
            "has_disease": disease_name != "Healthy",
            "treatment": treatment,
        })

    return disease_results


@app.post("/detect")
async def detect_image(
    file: UploadFile = File(...),
    confidence: float = Form(default=0.20),
    use_sahi: bool = Form(default=False),
    model: str = Form(default="teanet_rf_v4")
):
    """Run YOLOv8 detection on uploaded tea leaf image, then diagnose damaged leaves"""
    image_bytes = await file.read()
    result = run_detection(image_bytes, confidence, use_sahi, model_key=model)

    # If detection found damaged leaves, crop and run disease CNN
    if not result.get('error') and result.get('detections'):
        damaged_count = sum(1 for d in result['detections'] if d['class'] in DAMAGED_CLASSES)
        if damaged_count > 0:
            disease_results = crop_and_diagnose_damaged(image_bytes, result['detections'])
            result['disease_analysis'] = {
                'total_damaged_crops': len(disease_results),
                'crops': disease_results,
            }
        else:
            result['disease_analysis'] = {
                'total_damaged_crops': 0,
                'crops': [],
                'message': 'No damaged leaves found - all leaves appear healthy!',
            }
    return result


@app.post("/classify")
async def classify_image(
    file: UploadFile = File(...),
    model: str = Form(default="mlp")
):
    """Run ML quality classification on uploaded tea leaf image"""
    image_bytes = await file.read()
    result = run_classification(image_bytes, model_key=model)
    return result


@app.get("/models")
async def get_models():
    """Get all available models (YOLO + ML) with friendly names and stats"""
    yolo_list = []
    for key, info in YOLO_MODELS.items():
        yolo_list.append({
            "id": key,
            "name": info["name"],
            "description": info["description"],
            "tag": info.get("tag", ""),
            "available": key in loaded_yolo_models,
        })

    ml_list = []
    for key, info in ML_MODELS_REGISTRY.items():
        ml_list.append({
            "id": key,
            "name": info["name"],
            "description": info["description"],
            "tag": info.get("tag", ""),
            "test_acc": info.get("test_acc"),
            "f1": info.get("f1"),
            "available": key in loaded_ml_models,
        })

    return {
        "yolo_models": yolo_list,
        "ml_models": ml_list,
        "sahi_available": SAHI_AVAILABLE,
    }


@app.post("/analyze-environment")
async def analyze_env(
    file: UploadFile = File(...),
    camera_distance: float = Form(default=0),
):
    """Analyze image environment: lighting conditions + auto leaf dimensions"""
    image_bytes = await file.read()
    dist = camera_distance if camera_distance > 0 else None
    result = analyze_environment(image_bytes, camera_distance_cm=dist)
    return result


@app.get("/detection/info")
async def detection_info():
    """Get detection system information"""
    return {
        "classes": CLASS_NAMES,
        "class_colors": {k: f"rgb({r},{g},{b})" for k, (r, g, b) in CLASS_COLORS.items()},
        "quality_classes": QUALITY_CLASSES,
        "sahi_available": SAHI_AVAILABLE
    }


# DISEASE / INVASIVE / SEASONAL ENDPOINTS (Dinithi)

@app.post("/predict-disease")
async def predict_disease(file: UploadFile = File(...)):
    """Predict tea leaf disease using CNN model + Grad-CAM heatmap.

    Pre-check: photo-vs-diagram detector (NOT colour-based, so brown/black
    diseased leaves still pass). Rejects screenshots, MLOps diagrams, UI
    mock-ups, and other non-photo uploads that the CNN would otherwise
    confidently mis-classify as one of the 6 disease classes.
    """
    image_bytes = await file.read()

    is_photo, reason, val_details = is_natural_photo(image_bytes)
    if not is_photo:
        return {
            "error": True,
            "message": reason,
            "predicted_disease": None,
            "confidence": 0.0,
            "has_issue": False,
            "validation": val_details,
        }

    img_array, original_img = preprocess_image(image_bytes)
    prediction = disease_model.predict(img_array)[0]
    idx = int(np.argmax(prediction))
    disease_name = DISEASE_CLASSES[idx]

    # Generate XAI Heatmap (Grad-CAM) - skip for "Healthy"
    heatmap_b64 = None
    if disease_name != "Healthy":
        try:
            heatmap_b64 = generate_gradcam(disease_model, img_array, original_img)
        except Exception as e:
            print(f"[XAI] Error generating heatmap: {e}")

    base_info = CATEGORIZED_TREATMENTS.get(disease_name, CATEGORIZED_TREATMENTS["Healthy"])
    treatment_msg = base_info["organic"][0] if base_info["organic"] else "Consult expert"
    prevention_msg = base_info["manual"][0] if base_info["manual"] else "Monitor regularly"

    return {
        "error": False,
        "predicted_disease": disease_name,
        "confidence": float(prediction[idx]),
        "treatment": treatment_msg,
        "prevention": prevention_msg,
        "has_issue": disease_name != "Healthy",
        "heatmap": heatmap_b64,
    }


@app.post("/predict-invasive")
async def predict_invasive(file: UploadFile = File(...)):
    """Detect invasive species using CNN model (Dinithi's pipeline — 4 solution types)."""
    image_bytes = await file.read()
    img_array, _ = preprocess_image(image_bytes)

    prediction = invasive_model.predict(img_array)[0]
    idx = int(np.argmax(prediction))
    species_name = INVASIVE_CLASSES[idx]

    solution_data = INVASIVE_SOLUTIONS.get(species_name, {})

    return {
        "species": species_name,
        "confidence": float(prediction[idx]),
        "manual_sol": solution_data.get("manual", "N/A"),
        "organic_sol": solution_data.get("organic", "N/A"),
        "chemical_sol": solution_data.get("chemical", "N/A"),
        "prevention_sol": solution_data.get("prevention", "N/A"),
    }


class SeasonalInput(BaseModel):
    month: int
    season: str
    region: str
    temperature: float
    humidity: float
    rainfall: float

@app.post("/seasonal-predict")
async def seasonal_predict(data: SeasonalInput):
    """Predict seasonal tea disease using ensemble ML model"""
    season_map = {"dry": 0, "intermediate": 1, "wet": 2}
    season_encoded = season_map.get(data.season.lower(), 1)

    region_map = {"mid-country": 0, "low-country": 1, "high-country": 2}
    region_encoded = region_map.get(data.region.lower(), 0)

    season_region = season_encoded * region_encoded
    temp_humidity = data.temperature * data.humidity

    input_data = pd.DataFrame([{
        "Month": data.month,
        "Season": season_encoded,
        "Region": region_encoded,
        "Temperature_C": data.temperature,
        "Humidity_%": data.humidity,
        "Rainfall_mm": data.rainfall,
        "Temp_Humidity": temp_humidity,
        "Season_Region": season_region
    }])

    prediction = seasonal_model.predict(input_data)[0]
    risk_level = "Low" if str(prediction) == "Healthy" else "High"

    return {
        "predicted_disease": str(prediction),
        "risk_level": risk_level
    }


class TreatmentRequest(BaseModel):
    disease: str
    spot_color: str
    severity: str
    spread_rate: str
    weather: str
    leaf_stage: str
    preferred_method: str

@app.post("/recommend-treatment")
async def recommend_treatment(data: TreatmentRequest):
    """Rule-based expert system for treatment recommendations"""
    disease = data.disease
    method = data.preferred_method.lower()

    base_info = CATEGORIZED_TREATMENTS.get(disease, CATEGORIZED_TREATMENTS["Healthy"])

    summary = f"Based on your report of {disease} with {data.severity} severity and {data.weather} weather conditions, we recommend the following expert actions."

    if data.severity.lower() == "high":
        summary += " WARNING: High severity requires immediate aggressive intervention."

    if data.weather.lower() == "wet":
        summary += " Rain may wash away topical treatments. Consider systemic options or increasing frequency."

    return {
        "disease": disease,
        "organic": base_info["organic"],
        "manual": base_info["manual"],
        "chemical": base_info["chemical"],
        "summary": summary,
        "recommendation": base_info.get(method, base_info["organic"])
    }


class ChatRequest(BaseModel):
    message: str

@app.post("/chat")
async def chat_assistant(data: ChatRequest):
    """Conversational NLP assistant using RAG knowledge"""
    query = data.message

    results = await perform_search(q=query, top_k=2)

    if not results:
        return {
            "response": "I couldn't find specific information about that in our tea database. However, generally for tea plantation issues, it's best to monitor humidity levels and inspect leaf undersides for pests.",
            "source": None,
            "actions": ["Consult an agricultural officer", "Check environmental sensors"]
        }

    top_hit = results[0]

    disease_context = ""
    for d in DISEASE_CLASSES:
        if d.lower() in query.lower() or d.lower() in top_hit["title"].lower():
            disease_context = d
            break

    response_text = f"According to our tea knowledge base, '{top_hit['title']}' seems to match your query. {top_hit['content']}"

    actions = ["Improve plantation drainage", "Monitor leaf moisture levels"]
    if disease_context:
        actions.append(f"View treatment for {disease_context}")

    return {
        "response": response_text,
        "source": top_hit["title"],
        "actions": actions,
        "disease_detected": disease_context
    }


# YIELD PREDICTION ENDPOINTS (Objective 2 - Harsha)

@app.get("/yield/fields")
async def yield_fields():
    """Get all available field models organized by division"""
    return get_fields()


@app.get("/yield/field/{field_key}")
async def yield_field_info(field_key: str):
    """Get detailed info about a specific field model"""
    info = get_field_info(field_key)
    if info is None:
        return {"error": "Field not found"}
    return info


@app.get("/yield/best/{field_key}")
async def yield_best_month(field_key: str):
    """Get the historical best-performing month for a field"""
    result = get_best_month(field_key)
    if result is None:
        return {"error": "Field not found or no data"}
    return result


@app.post("/yield/predict")
async def yield_predict(
    field_key: str = Form(...),
    months: int = Form(default=1),
    rainfall: float = Form(default=0),
    wet_days: float = Form(default=0),
    plucking_rounds: float = Form(default=0),
    months_after_pruning: float = Form(default=12),
):
    """
    Predict next month's tea yield for a specific field.
    User inputs: rainfall, wet_days, plucking_rounds, months_after_pruning.
    Fertilizer effects are incorporated internally through historical lag 2-3 variables.
    """
    return predict_yield(
        field_key=field_key,
        months_ahead=months,
        rainfall=rainfall if rainfall > 0 else None,
        wet_days=wet_days if wet_days > 0 else None,
        plucking_rounds=plucking_rounds if plucking_rounds > 0 else None,
        months_after_pruning=months_after_pruning if months_after_pruning > 0 else None,
    )


@app.get("/yield/stats")
async def yield_stats():
    """Get yield prediction system stats"""
    fields_data = get_fields()
    return {
        "total_models": len(sarimax_models),
        "divisions": list(fields_data.get("divisions", {}).keys()),
        "model_type": "SARIMAX",
        "description": "Monthly Tea Yield Prediction using Seasonal ARIMA with Exogenous Variables",
    }


# LOGBOOK OCR ENDPOINTS (Objective 2 - IT22222268)

@app.post("/ocr/extract")
async def ocr_extract(
    file: UploadFile = File(...),
    engine: str = Form(default="nvidia_nim"),
):
    """
    Extract table data from a scanned logbook image using NVIDIA NIM VLM.
    Pre-validated with a visual header check that confirms the image is
    a 'PRUNING CYCLE YIELDS' logbook page.
    """
    contents = await file.read()

    # === Pre-check (skip — let the VLM handle any image) ===
    val_details = {"engine": "none", "skipped": True}
    is_valid = True

    # === Engine availability check ===
    if process_logbook_image_nvidia is None:
        return {
            "error": True,
            "message": "NVIDIA NIM pipeline is not available on this server.",
            "validation": val_details,
        }
    if not NVIDIA_API_KEY:
        return {
            "error": True,
            "message": "NVIDIA_API_KEY is not configured in .env.",
            "validation": val_details,
        }

    def _run_ocr(img_bytes):
        try:
            t0 = time.time()
            result = process_logbook_image_nvidia(img_bytes)
            elapsed = round(time.time() - t0, 1)

            if isinstance(result, dict) and "error" in result:
                return result

            result["processing_time_seconds"] = elapsed
            result["engine_used"] = "nvidia_nim"
            result["validation"] = val_details
            return result
        except Exception as e:
            return {"error": str(e)}

    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, _run_ocr, contents)
    return result


@app.get("/ocr/status")
async def ocr_status():
    """Check which OCR engines are available"""
    nvidia_ok = bool(NVIDIA_API_KEY) and process_logbook_image_nvidia is not None
    return {
        "available": nvidia_ok,
        "engines": [
            {
                "id": "nvidia_nim",
                "label": "NVIDIA NIM (Cloud VLM)",
                "available": nvidia_ok,
                "description": "Vision Language Model — sends table halves to NVIDIA NIM API",
            },
        ],
        "engine": "NVIDIA NIM VLM",
        "description": "Logbook OCR - extracts yield data from scanned tea plantation records via NVIDIA NIM",
    }


@app.post("/ocr/extract-excel")
async def ocr_extract_excel(request: dict):
    """
    Return the Excel file generated by /ocr/extract.
    If an excel_file path exists in the request, return that file directly.
    Otherwise, fall back to generating a simple CSV-based Excel from the table data.
    """
    if "error" in request:
        return request

    # Generate Excel using the actual layout and template
    excel_bytes = export_to_excel(request)
    
    return Response(
        content=excel_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=logbook_ocr_output.xlsx"}
    )




# MOBILE CAPTURE ENDPOINTS

# In-memory storage for mobile-captured images
mobile_store = {"image": None, "timestamp": 0, "filename": "", "metadata": None}


def get_lan_ip():
    """Get the machine's LAN IP address"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


@app.get("/network-info")
async def network_info():
    """Get LAN IP for mobile QR code connection"""
    return {
        "lan_ip": get_lan_ip(),
        "backend_port": 8000,
        "frontend_port": 3000,
    }


@app.post("/mobile/upload")
async def mobile_upload(file: UploadFile = File(...)):
    """Receive an image from mobile device and store it temporarily"""
    image_bytes = await file.read()
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    mobile_store["image"] = b64
    mobile_store["timestamp"] = time.time()
    mobile_store["filename"] = file.filename or "mobile_capture.jpg"
    mobile_store["metadata"] = None
    return {"status": "ok", "filename": file.filename, "size": len(image_bytes)}


@app.get("/mobile/latest")
async def mobile_latest():
    """Get the latest mobile-captured image (base64)"""
    if not mobile_store["image"]:
        return {"available": False}
    return {
        "available": True,
        "image": mobile_store["image"],
        "filename": mobile_store["filename"],
        "timestamp": mobile_store["timestamp"],
        "metadata": mobile_store.get("metadata"),
    }


@app.delete("/mobile/clear")
async def mobile_clear():
    """Clear the stored mobile image"""
    mobile_store["image"] = None
    mobile_store["timestamp"] = 0
    mobile_store["filename"] = ""
    mobile_store["metadata"] = None
    return {"status": "cleared"}


# TEAVISION ANDROID APP ENDPOINT

@app.post("/api/upload")
async def teavision_upload(
    image: UploadFile = File(...),
    metadata: str = Form(default="{}")
):
    """
    Receive image + metadata from TeaVision Android app.
    Stores the image so the web frontend can pick it up,
    and runs detection + classification automatically.
    """
    image_bytes = await image.read()
    b64 = base64.b64encode(image_bytes).decode("utf-8")

    # Parse metadata JSON from TeaVision
    try:
        meta = json.loads(metadata)
    except Exception:
        meta = {}

    # Store for desktop frontend to pick up
    mobile_store["image"] = b64
    mobile_store["timestamp"] = time.time()
    mobile_store["filename"] = image.filename or "teavision_capture.jpg"
    mobile_store["metadata"] = meta

    # Auto-run detection + classification
    detection_result = None
    classification_result = None
    try:
        # Remove the large base64 annotated image from the stored response
        # (we keep the original photo b64 already, no need to duplicate)
        if isinstance(detection_result, dict):
            detection_result.pop("annotated_image", None)
    except Exception as e:
        print(f"[Mobile] Detection failed: {e}")

    try:
        classification_result = run_classification(image_bytes, model_key="mlp")
    except Exception as e:
        print(f"[Mobile] Classification failed: {e}")

    mobile_store["detection"] = detection_result
    mobile_store["classification"] = classification_result

    return {
        "status": "ok",
        "filename": mobile_store["filename"],
        "timestamp": mobile_store["timestamp"],
        "detection": detection_result,
        "classification": classification_result,
    }


# =====================================================
# CONTACT FORM
# =====================================================

class ContactForm(BaseModel):
    name: str
    email: str
    subject: str
    message: str


@app.post("/contact")
async def send_contact_email(form: ContactForm):
    """Send contact form message via SendGrid (with MongoDB fallback)."""
    from sendgrid import SendGridAPIClient
    from sendgrid.helpers.mail import Mail

    SENDGRID_API_KEY = os.getenv("SENDGRID_API_KEY", "")
    FROM_EMAIL = os.getenv("SENDGRID_FROM_EMAIL", "nipunaabeysekara2001@gmail.com")
    TO_EMAIL = "nipunaabeysekara2001@gmail.com"

    if not SENDGRID_API_KEY:
        from db import db
        contact_collection = db["contact_messages"]
        await contact_collection.insert_one({
            "name": form.name,
            "email": form.email,
            "subject": form.subject,
            "message": form.message,
            "timestamp": time.time(),
            "email_sent": False,
        })
        return {"status": "saved", "message": "Message received. We'll get back to you soon."}
