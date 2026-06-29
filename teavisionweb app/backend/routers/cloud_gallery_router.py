"""
Cloud Gallery Router — endpoints for mobile app uploads (Cloudinary + MongoDB)
Handles logbook entries and tea leaf image metadata.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
from db import db

router = APIRouter(prefix="/api/cloud", tags=["Cloud Gallery"])

# ── Collections ──
logbook_col = db.logbook_entries
tea_leaves_col = db.teavision_images


# ── Models ──

class LogbookEntry(BaseModel):
    imageUrls: List[str]
    division: str
    estate: str
    dateFrom: str
    dateTo: str
    notes: str = ""


class TeaLeafEntry(BaseModel):
    imageUrls: List[str]
    fieldId: str
    division: str
    estate: str
    capturedDate: str
    grade: str
    notes: str = ""


# ── Logbook Endpoints ──

@router.post("/logbook")
async def save_logbook(entry: LogbookEntry):
    doc = entry.model_dump()
    doc["uploadedAt"] = int(datetime.now().timestamp() * 1000)
    result = await logbook_col.insert_one(doc)
    return {"success": True, "id": str(result.inserted_id)}


@router.get("/logbook")
async def get_logbooks(limit: int = 50):
    cursor = logbook_col.find().sort("uploadedAt", -1).limit(limit)
    docs = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        docs.append(doc)
    return {"documents": docs}


# ── Tea Leaves Endpoints ──

@router.post("/tea-leaves")
async def save_tea_leaves(entry: TeaLeafEntry):
    doc = entry.model_dump()
    doc["uploadedAt"] = int(datetime.now().timestamp() * 1000)
    result = await tea_leaves_col.insert_one(doc)
    return {"success": True, "id": str(result.inserted_id)}


@router.get("/tea-leaves")
async def get_tea_leaves(limit: int = 50):
    cursor = tea_leaves_col.find().sort("uploadedAt", -1).limit(limit)
    docs = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        docs.append(doc)
    return {"documents": docs}


# ── Stats ──

@router.get("/stats")
async def get_stats():
    logbook_count = await logbook_col.count_documents({})
    tea_leaf_count = await tea_leaves_col.count_documents({})
    return {
        "logbookCount": logbook_count,
        "teaLeafCount": tea_leaf_count,
    }
