import os
import re
import json
import shutil
from pathlib import Path
from io import BytesIO
from typing import List, Optional

import pdfplumber
import PyPDF2
import requests
import pytesseract
from pdf2image import convert_from_path
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# ========== CONFIGURATION ==============
# You might want to make these configurable via environment variables
PDF_PASSWORD = os.getenv("PDF_PASSWORD", "bhm_251019")
MODEL_NAME = os.getenv("MODEL_NAME", "llama3:8b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")

# Set paths for Tesseract and Poppler - adapting from original script but making them more robust or configurable if needed.
# Ideally these should be in PATH, but keeping original logic for now if they are specific to the environment.
# If running on a different machine, these paths might need to be updated or removed if tools are in PATH.
# For this server implementation, I will assume they are in the system PATH or set via env vars, 
# but I'll keep the specific paths from the script as defaults for the user's specific environment if they match.
# However, hardcoded paths are risky. I will try to use defaults and let the user override.

# Original paths for reference:
# pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
# POPPLER_PATH = r"C:\Users\srima\Downloads\Release-25.07.0-0\poppler-25.07.0\Library\bin"

# I will comment them out and rely on system PATH or env vars for a more generic server, 
# but add a note.
# pytesseract.pytesseract.tesseract_cmd = ... 
# POPPLER_PATH = ...

app = FastAPI(title="Contract Risk Assessment API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class Risk(BaseModel):
    category: str
    subcategory: Optional[str] = None
    severity: str
    reference: Optional[str] = None
    match: str
    context: str
    reason: str
    remediation_suggestion: str
    section_heading: Optional[str] = None
    document: str
    page: int

class AnalysisResponse(BaseModel):
    filename: str
    risks: List[Risk]
    total_risks: int

# ========== HELPER FUNCTIONS (Adapted from run_risk_poc.py) ===========

def unlock_pdf_bytes(file_bytes: bytes, password: str) -> Optional[BytesIO]:
    try:
        infile = BytesIO(file_bytes)
        reader = PyPDF2.PdfReader(infile)
        if reader.is_encrypted:
            try:
                reader.decrypt(password)
            except:
                print(f"    [Unlock ERROR] Password failed")
                return None
        writer = PyPDF2.PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        buffer = BytesIO()
        writer.write(buffer)
        buffer.seek(0)
        return buffer
    except Exception as e:
        print(f"Error unlocking PDF: {e}")
        return None

def pdf_to_page_texts(file_bytes: bytes, filename: str) -> List[tuple]:
    page_texts = []

    # Try to unlock first
    unlocked_pdf = unlock_pdf_bytes(file_bytes, PDF_PASSWORD)
    if unlocked_pdf is None:
        print(f"  [ERROR] Could not unlock {filename}")
        return []

    # Try pdfplumber first (for text-based PDFs)
    try:
        with pdfplumber.open(unlocked_pdf) as pdf:
            for i, page in enumerate(pdf.pages):
                page_text = page.extract_text()
                if page_text and len(page_text.strip()) > 50:
                    page_texts.append((i + 1, page_text))
    except Exception as e:
        print(f"  [Warning] pdfplumber failed on {filename}: {e}")

    # If we got good text, return it
    if page_texts and sum(len(t[1]) for t in page_texts) > 200:
        return page_texts

    # Otherwise, fallback to OCR
    print(f"  [OCR] PDF appears to be scanned/image-based. Running OCR...")
    page_texts = []

    try:
        # Save unlocked buffer to temp file for pdf2image
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp_pdf:
            unlocked_pdf.seek(0)
            tmp_pdf.write(unlocked_pdf.read())
            tmp_pdf.flush()
            tmp_path = tmp_pdf.name

        # Convert to images and OCR
        # Note: poppler_path might need to be configured if not in PATH
        images = convert_from_path(tmp_path, dpi=300) 
        for i, img in enumerate(images):
            ocr_text = pytesseract.image_to_string(img, lang='eng+kor')
            if ocr_text and len(ocr_text.strip()) > 50:
                page_texts.append((i + 1, ocr_text))

        os.unlink(tmp_path)

    except Exception as e:
        print(f"  [ERROR] OCR failed on {filename}: {e}")

    return page_texts

def analyze_risks_with_ai(page_text: str, docname: str, page_num: int) -> List[dict]:
    prompt = f"""
You are THE MOST STRICT EPC contract risk reviewer.
Analyze this contract page and FLAG EVERY clause that could create ANY risk for a supplier.

For each risk, output:
- category (Indemnity, Warranty, Termination, Liquidated Damages, Insurance, Assignment, etc.)
- subcategory (survival, for convenience, uncapped, etc.)
- severity (High/Medium/Low)
- reference (section/clause heading if present)
- match (exact risky text)
- context (2-3 sentences)
- reason (WHY risky for supplier)
- remediation_suggestion (how to fix/negotiate)
- section_heading (Clause X, Article Y, or "N/A")

Return ONLY a valid JSON array. If no risks, return [].

Contract text:
{page_text[:3500]}
JSON response:
"""

    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,
                    "num_predict": 2000
                }
            },
            timeout=120
        )

        if response.status_code != 200:
            print(f"  [Error] Ollama API error: {response.status_code}")
            return []

        result = response.json()['response']
        json_match = re.search(r'\[.*\]', result, re.DOTALL)
        if not json_match:
            return []

        risks = json.loads(json_match.group())
        for risk in risks:
            risk["document"] = docname
            risk["page"] = page_num
        return risks

    except Exception as e:
        print(f"  [Error] AI failed on {docname} p{page_num}: {e}")
        return []

# ========== API ENDPOINTS ============

@app.post("/analyze", response_model=AnalysisResponse)
async def analyze_contract(file: UploadFile = File(...)):
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    content = await file.read()
    
    # Extract text
    page_texts = pdf_to_page_texts(content, file.filename)
    
    if not page_texts:
        return AnalysisResponse(filename=file.filename, risks=[], total_risks=0)

    all_risks = []
    for page_num, txt in page_texts:
        page_risks = analyze_risks_with_ai(txt, file.filename, page_num)
        if page_risks:
            all_risks.extend(page_risks)

    return AnalysisResponse(
        filename=file.filename,
        risks=all_risks,
        total_risks=len(all_risks)
    )

@app.get("/health")
def health_check():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
