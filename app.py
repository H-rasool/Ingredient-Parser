# app.py
# FastAPI service: fetch OFF ingredients from MongoDB and parse them with ingredient-parser-nlp

import os
import re
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from pymongo import MongoClient

# Parser (no top-level type imports to avoid import errors on some versions)
from ingredient_parser import parse_ingredient

# ---------------------------------------------------------------------
# Environment & Connections
# ---------------------------------------------------------------------
load_dotenv()
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("MONGO_DB", "off")
COLL_NAME = os.getenv("MONGO_COLLECTION", "products")

client = MongoClient(MONGO_URI, uuidRepresentation="standard")
coll = client[DB_NAME][COLL_NAME]

app = FastAPI(title="OFF Ingredients API + Parser")

# Optional: make first-run smoother if NLTK resources are missing
try:
    import nltk
    try:
        nltk.data.find("taggers/averaged_perceptron_tagger_eng")
    except LookupError:
        nltk.download("averaged_perceptron_tagger_eng")
except Exception:
    pass

# ---------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------
def coalesce_ingredients(doc: dict) -> Optional[str]:
    """Prefer English text, else fallback to generic field."""
    return doc.get("ingredients_text_en") or doc.get("ingredients_text")

# Split on commas, but NOT inside (), [] or {} (to keep sub-ingredient groups intact)
_SPLIT_RX = re.compile(r",\s*(?![^()\[\]{}]*[\)\]\}])")
def smart_split(ingredients: str) -> List[str]:
    return [p.strip() for p in _SPLIT_RX.split(ingredients) if p.strip()]

# OFF sometimes has HTML tags in *_with_allergens; strip if present
_HTML_RX = re.compile(r"<[^>]+>")
def _strip_tags(s: str) -> str:
    return _HTML_RX.sub("", s)

# -------- robust normalization helpers for ingredient_parser outputs -----
def _as_list(x):
    if x is None:
        return []
    return x if isinstance(x, (list, tuple)) else [x]

def _first_text(x):
    seq = _as_list(x)
    if not seq:
        return None
    obj = seq[0]
    return getattr(obj, "text", str(obj)) if obj is not None else None

def _first_confidence(x):
    seq = _as_list(x)
    if not seq:
        return None
    return getattr(seq[0], "confidence", None)

def serialize_amount(amounts) -> Optional[dict]:
    """Amounts can be single or list; return a simple dict or None."""
    seq = _as_list(amounts)
    if not seq:
        return None
    a = seq[0]
    qty = getattr(a, "quantity", None)
    unit = getattr(a, "unit", None)
    return {"quantity": qty, "unit": str(unit) if unit is not None else None}

def serialize_parsed(pi) -> dict:
    """Compact JSON for a ParsedIngredient."""
    return {
        "raw": getattr(pi, "sentence", None),
        "name": _first_text(getattr(pi, "name", None)),
        "amount": serialize_amount(getattr(pi, "amount", None)),
        "preparation": _first_text(getattr(pi, "preparation", None)),
        "comment": _first_text(getattr(pi, "comment", None)),
        "confidence": _first_confidence(getattr(pi, "name", None)),
    }

# ---------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------
class IngredientOut(BaseModel):
    barcode: str
    ingredients: Optional[str]

class ParsedItem(BaseModel):
    raw: str
    name: Optional[str]
    amount: Optional[dict]
    preparation: Optional[str]
    comment: Optional[str]
    confidence: Optional[float] = None
    error: Optional[str] = None

class ParsedResponse(BaseModel):
    barcode: str
    ingredients_raw: Optional[str]
    parsed: List[ParsedItem]

# ---------------------------------------------------------------------
# Basic “raw ingredients” endpoints
# ---------------------------------------------------------------------
@app.get("/ingredients/{barcode}", response_model=IngredientOut)
def get_by_barcode(barcode: str):
    doc = coll.find_one(
        {"$or": [{"_id": barcode}, {"code": barcode}]},
        {"ingredients_text_en": 1, "ingredients_text": 1, "_id": 1}
    )
    if not doc:
        raise HTTPException(404, detail="Product not found")
    return {"barcode": str(doc.get("_id")), "ingredients": coalesce_ingredients(doc)}

@app.get("/ingredients", response_model=list[IngredientOut])
def list_ingredients(limit: int = Query(20, ge=1, le=200)):
    cursor = coll.find(
        {}, {"ingredients_text_en": 1, "ingredients_text": 1, "_id": 1}
    ).limit(limit)
    return [{"barcode": str(d["_id"]), "ingredients": coalesce_ingredients(d)} for d in cursor]

# ---------------------------------------------------------------------
# Parsed endpoints
# ---------------------------------------------------------------------
@app.get("/ingredients/{barcode}/parsed", response_model=ParsedResponse)
def parse_by_barcode(barcode: str):
    doc = coll.find_one(
        {"$or": [{"_id": barcode}, {"code": barcode}]},
        {"ingredients_text_en": 1, "ingredients_text": 1, "_id": 1}
    )
    if not doc:
        raise HTTPException(404, detail="Product not found")

    raw = coalesce_ingredients(doc)
    raw = _strip_tags(raw) if raw else raw

    if not raw:
        return {"barcode": str(doc["_id"]), "ingredients_raw": None, "parsed": []}

    parts = smart_split(raw)
    parsed: List[dict] = []
    for p in parts:
        try:
            pi = parse_ingredient(p)
            parsed.append(serialize_parsed(pi))
        except Exception as e:
            parsed.append({
                "raw": p, "name": None, "amount": None,
                "preparation": None, "comment": None,
                "confidence": None, "error": str(e)
            })

    return {"barcode": str(doc["_id"]), "ingredients_raw": raw, "parsed": parsed}

@app.get("/ingredients/parsed", response_model=list[ParsedResponse])
def parse_batch(limit: int = Query(10, ge=1, le=50)):
    """
    Parse the first N products. Keep limit modest—parsing is CPU-bound.
    """
    cursor = coll.find(
        {}, {"ingredients_text_en": 1, "ingredients_text": 1, "_id": 1}
    ).limit(limit)

    out: List[ParsedResponse] = []
    for doc in cursor:
        raw = coalesce_ingredients(doc)
        raw = _strip_tags(raw) if raw else raw
        parts = smart_split(raw) if raw else []
        parsed: List[dict] = []
        for p in parts:
            try:
                pi = parse_ingredient(p)
                parsed.append(serialize_parsed(pi))
            except Exception as e:
                parsed.append({
                    "raw": p, "name": None, "amount": None,
                    "preparation": None, "comment": None,
                    "confidence": None, "error": str(e)
                })
        out.append({"barcode": str(doc["_id"]), "ingredients_raw": raw, "parsed": parsed})
    return out

# ---------------------------------------------------------------------
# Simple HTML view for a single barcode (nice to eyeball results)
# ---------------------------------------------------------------------
@app.get("/ingredients/{barcode}/parsed/html", response_class=HTMLResponse)
def parse_html(barcode: str):
    # reuse the JSON logic to keep behavior identical
    result = parse_by_barcode(barcode)
    rows = "\n".join(
        f"<tr><td>{i+1}</td>"
        f"<td>{(p.get('raw') or '').replace('<','&lt;').replace('>','&gt;')}</td>"
        f"<td>{p.get('name') or ''}</td>"
        f"<td>{(p.get('amount') or {}).get('quantity','')}</td>"
        f"<td>{(p.get('amount') or {}).get('unit','')}</td>"
        f"<td>{p.get('preparation') or ''}</td>"
        f"<td>{p.get('comment') or ''}</td>"
        f"<td>{p.get('confidence') if p.get('confidence') is not None else ''}</td>"
        f"<td>{p.get('error') or ''}</td>"
        f"</tr>"
        for i, p in enumerate(result["parsed"])
    )
    raw_safe = (result["ingredients_raw"] or "").replace("<", "&lt;").replace(">", "&gt;")
    return f"""
    <html>
      <head>
        <title>Parsed Ingredients – {result['barcode']}</title>
        <meta charset="utf-8" />
        <style>
          body {{ font-family: system-ui, Segoe UI, Arial; padding: 20px; }}
          table {{ border-collapse: collapse; width: 100%; }}
          th, td {{ border: 1px solid #ddd; padding: 8px; vertical-align: top; }}
          th {{ background: #f5f5f5; text-align: left; }}
          caption {{ text-align: left; margin-bottom: 8px; font-weight: 600; }}
          code {{ background:#f6f8fa; padding:2px 4px; border-radius:4px; }}
        </style>
      </head>
      <body>
        <h2>Barcode: {result['barcode']}</h2>
        <p><b>Raw:</b> <code>{raw_safe}</code></p>
        <table>
          <caption>Parsed Items</caption>
          <thead>
            <tr>
              <th>#</th><th>Raw</th><th>Name</th><th>Qty</th><th>Unit</th>
              <th>Prep</th><th>Comment</th><th>Conf.</th><th>Error</th>
            </tr>
          </thead>
          <tbody>{rows}</tbody>
        </table>
      </body>
    </html>
    """
