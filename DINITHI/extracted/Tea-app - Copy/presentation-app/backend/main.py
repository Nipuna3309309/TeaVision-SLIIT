"""
Unified Tea Analysis System - FastAPI Backend
Combines RAG Knowledge Base + YOLOv8 Detection
Project: 25-26J-133
"""

import json
import joblib
import csv
import socket
import time
import base64
import numpy as np
from pathlib import Path
from typing import List, Optional
from fastapi import FastAPI, Query, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd
import tensorflow as tf
from PIL import Image
import io

# ===== NEW IMPORTS FOR YOUR MODELS =====
import tensorflow as tf
import cv2
import pickle

from detection import (
    run_detection, run_classification, analyze_environment,
    SAHI_AVAILABLE, CLASS_NAMES, CLASS_COLORS, QUALITY_CLASSES,
    YOLO_MODELS, ML_MODELS_REGISTRY, loaded_yolo_models, loaded_ml_models, ml_model_info
)

# Initialize FastAPI
app = FastAPI(
    title="Tea Analysis System API",
    description="Unified API for Tea Leaf Detection + Knowledge Retrieval | Project 25-26J-133",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)





# LOAD YOUR AI MODELS

MODEL_DIR = Path(__file__).parent / "ml_models"

print("[AI] Loading CNN and Seasonal Models...")

disease_model = tf.keras.models.load_model(MODEL_DIR / "tea_leaf_disease_cnn_model.keras")
invasive_model = tf.keras.models.load_model(MODEL_DIR / "invasive_species_cnn_model.keras")

seasonal_model = joblib.load(MODEL_DIR / "tea_seosanal_final_ensemble_model.pkl")

print("[AI] Models loaded successfully")

# Class labels (update if your training labels differ)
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

# Image Preprocessing functions

def preprocess_image(image_bytes):
    # Both disease and invasive models expect (256, 256, 3) 
    # Both models have built-in Rescaling layers, so DO NOT divide by 255.0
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
    """
    try:
        # 1. Target the last convolutional layer
        conv_layers = [l for l in model.layers if 'conv' in l.name.lower()]
        if not conv_layers:
            return None
        target_layer = conv_layers[-1]

        # 2. Build a Grad-Model that bypasses "never called" errors
        # We find the input of the first layer and output of target/last layers
        try:
            # Try functional-style access first
            grad_model = tf.keras.Model(
                [model.inputs], 
                [target_layer.output, model.output]
            )
        except:
            # Fallback for strict Sequential models in Keras 3
            # We create a new Functional model that mimics the Sequential one
            inputs = tf.keras.Input(shape=model.input_shape[1:])
            x = inputs
            target_out = None
            for layer in model.layers:
                x = layer(x)
                if layer.name == target_layer.name:
                    target_out = x
            grad_model = tf.keras.Model(inputs, [target_out, x])

        # 3. Compute Gradients
        with tf.GradientTape() as tape:
            conv_outputs, predictions = grad_model(img_array)
            pred_index = tf.argmax(predictions[0])
            loss = predictions[:, pred_index]

        grads = tape.gradient(loss, conv_outputs)
        pooled_grads = tf.reduce_mean(grads, axis=(0, 1, 2))

        # 4. Generate Heatmap
        conv_outputs = conv_outputs[0]
        heatmap = tf.reduce_sum(tf.multiply(pooled_grads, conv_outputs), axis=-1)

        # 5. Post-process
        heatmap = tf.maximum(heatmap, 0)
        max_val = tf.math.reduce_max(heatmap)
        if max_val == 0:
            return None
        heatmap /= (max_val + 1e-10)
        heatmap = heatmap.numpy()

        # Apply threshold to focus on high-impact areas (remove low-level noise)
        heatmap[heatmap < 0.2] = 0 

        # resize to match original image
        heatmap = cv2.resize(heatmap, (original_img.shape[1], original_img.shape[0]))
        heatmap = np.uint8(255 * heatmap)
        heatmap = cv2.applyColorMap(heatmap, cv2.COLORMAP_JET)
        heatmap = cv2.cvtColor(heatmap, cv2.COLOR_BGR2RGB) # Convert heatmap to RGB to match original_img
        
        # Create a mask to keep the original image where heatmap is 0 (transparency)
        mask = (heatmap.sum(axis=2) > 0).astype(np.uint8)[:,:,np.newaxis]
        
        # Blend only where heatmap exists
        heatmap_colored = heatmap.copy()
        superimposed = original_img.copy()
        
        # Only overlay the heatmap in regions where it's significant
        cv2.addWeighted(original_img, 0.6, heatmap_colored, 0.4, 0, superimposed)
        
        # Combine: Use superimposed where mask is 1, original where mask is 0
        final_img = (superimposed * mask) + (original_img * (1 - mask))
        final_img = np.uint8(final_img)
        final_img = cv2.cvtColor(final_img, cv2.COLOR_RGB2BGR) # Prep for storage/display (JPG expects BGR)
        
        _, buffer = cv2.imencode('.jpg', final_img)
        return base64.b64encode(buffer).decode('utf-8')
        
    except Exception as e:
        print(f"[XAI Critical Error] {str(e)}")
        return None

# Image Endpoints

@app.post("/predict-disease")
async def predict_disease(file: UploadFile = File(...)):
    image_bytes = await file.read()
    img_array, original_img = preprocess_image(image_bytes)

    prediction = disease_model.predict(img_array)[0]
    idx = int(np.argmax(prediction))
    disease_name = DISEASE_CLASSES[idx]
    
    # Generate XAI Heatmap (Grad-CAM) - EXCLUDE Healthy class
    heatmap_b64 = None
    if disease_name != "Healthy":
        try:
            heatmap_b64 = generate_gradcam(disease_model, img_array, original_img)
        except Exception as e:
            print(f"[XAI] Error generating heatmap: {e}")

    # Get treatment info from the new categorized structure
    base_info = CATEGORIZED_TREATMENTS.get(disease_name, CATEGORIZED_TREATMENTS["Healthy"])
    treatment_msg = base_info["organic"][0] if base_info["organic"] else "Consult expert"
    prevention_msg = base_info["manual"][0] if base_info["manual"] else "Monitor regularly"

    return {
        "predicted_disease": disease_name,
        "confidence": float(prediction[idx]),
        "treatment": treatment_msg,
        "prevention": prevention_msg,
        "has_issue": disease_name != "Healthy",
        "heatmap": heatmap_b64
    }


@app.post("/predict-invasive")
async def predict_invasive(file: UploadFile = File(...)):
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
        "prevention_sol": solution_data.get("prevention", "N/A")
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
    # Map season to integer
    season_map = {"dry": 0, "intermediate": 1, "wet": 2}
    season_encoded = season_map.get(data.season.lower(), 1) # Default to intermediate

    # Map region to integer
    region_map = {"mid-country": 0, "low-country": 1, "high-country": 2}
    region_encoded = region_map.get(data.region.lower(), 0) # Default to mid

    # Calculate interaction features expected by the model
    season_region = season_encoded * region_encoded
    temp_humidity = data.temperature * data.humidity

    # Feature order: [Month, Season, Region, Temperature_C, Humidity_%, Rainfall_mm, Temp_Humidity, Season_Region]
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
    
    # Simple risk level logic based on prediction
    risk_level = "Low" if str(prediction) == "Healthy" else "High"

    return {
        "predicted_disease": str(prediction),
        "risk_level": risk_level
    }

# TREATMENT GUIDANCE

# Detailed Categorized Treatment Data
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
    }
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
    disease = data.disease
    method = data.preferred_method.lower()
    
    # Base recommendations for the disease
    base_info = CATEGORIZED_TREATMENTS.get(disease, CATEGORIZED_TREATMENTS["Healthy"])
    
    # Rule-Based Logic Adjustments
    summary = f"Based on your report of {disease} with {data.severity} severity and {data.weather} weather conditions, we recommend the following expert actions."
    
    # Severity adjustments
    if data.severity.lower() == "high":
        summary += " WARNING: High severity requires immediate aggressive intervention."
        # If severity is high, emphasize chemical even if organic is preferred
    
    if data.weather.lower() == "wet":
        summary += " Rain may wash away topical treatments. Consider systemic options or increasing frequency."

    return {
        "disease": disease,
        "organic": base_info["organic"],
        "manual": base_info["manual"],
        "chemical": base_info["chemical"],
        "summary": summary,
        "recommendation": base_info.get(method, base_info["organic"]) # Default to preferred or organic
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


@app.on_event("startup")
async def startup_event():
    """Load data when server starts"""
    try:
        load_data()
    except Exception as e:
        print(f"[RAG] Warning: Could not load knowledge base: {e}")
        print("[RAG] Proceeding with internal knowledge fallback.")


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


async def perform_search(q: str, method: str = "keyword", top_k: int = 5):
    """Helper function to search documents with RAG or internal fallback"""
    documents = corpus_data.get("documents", [])
    query_lower = q.lower()
    results = []

    # 1. Try RAG Corpus if available
    if documents:
        for doc in documents:
            content = doc.get("content", "").lower()
            title = doc.get("title", "").lower()
            
            score = 0
            if query_lower in title: score += 3
            if query_lower in content: score += 2
            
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
    """Search documents endpoint"""
    results = await perform_search(q, method, top_k)
    return SearchResponse(
        query=q,
        method=method,
        results=[SearchResult(**r) for r in results],
        total_results=len(results)
    )

class ChatRequest(BaseModel):
    message: str

@app.post("/chat")
async def chat_assistant(data: ChatRequest):
    """Conversational NLP assistant using RAG knowledge"""
    query = data.message
    
    # 1. Use the helper function instead of the endpoint directly
    results = await perform_search(q=query, top_k=2)
    
    if not results:
        return {
            "response": "I couldn't find specific information about that in our tea database. However, generally for tea plantation issues, it's best to monitor humidity levels and inspect leaf undersides for pests.",
            "source": None,
            "actions": ["Consult an agricultural officer", "Check environmental sensors"]
        }
    
    # 2. Get top result
    top_hit = results[0]
    
    # 3. Format conversational response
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
        "embedding_dim": 384
    }


# DETECTION ENDPOINTS

@app.post("/detect")
async def detect_image(
    file: UploadFile = File(...),
    confidence: float = Form(default=0.20),
    use_sahi: bool = Form(default=False),
    model: str = Form(default="teanet_pro")
):
    """Run YOLOv8 detection on uploaded tea leaf image"""
    image_bytes = await file.read()
    result = run_detection(image_bytes, confidence, use_sahi, model_key=model)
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
        detection_result = run_detection(image_bytes, confidence=0.20, use_sahi=False, model_key="teanet_pro")
        # Remove the large base64 annotated image from stored response to keep it light
        detection_summary = {
            "total_detections": detection_result.get("total_detections", 0),
            "quality_grade": detection_result.get("quality_grade", "N/A"),
            "class_counts": detection_result.get("class_counts", {}),
        }
    except Exception:
        detection_summary = None

    try:
        classification_result = run_classification(image_bytes, model_key="mlp")
        classification_summary = {
            "prediction": classification_result.get("prediction", "unknown"),
            "confidence": classification_result.get("confidence", {}),
            "model_used": classification_result.get("model_used", ""),
        }
    except Exception:
        classification_summary = None

    return {
        "status": "success",
        "message": "Image received and analyzed",
        "filename": image.filename,
        "size": len(image_bytes),
        "detection": detection_summary,
        "classification": classification_summary,
        "teavision_metadata": {
            "device": meta.get("device", {}),
            "measurement": meta.get("measurement", {}),
            "quality": meta.get("quality", {}),
            "color_analysis": meta.get("color_analysis", {}),
            "light_analysis": meta.get("light_analysis", {}),
            "capture": meta.get("capture", {}),
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
