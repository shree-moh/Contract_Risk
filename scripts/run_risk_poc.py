import os
import re
import json
from pathlib import Path
import pdfplumber
import pandas as pd
import PyPDF2
from io import BytesIO
import requests
from pdf2image import convert_from_path
import pytesseract

# ========== CONFIGURATION ==============
PDF_PASSWORD = "bhm_251019"
MODEL_NAME = "llama3:8b"
OLLAMA_URL = "http://localhost:11434/api/generate"

# Set paths for Tesseract and Poppler
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
POPPLER_PATH = r"C:\Users\srima\Downloads\Release-25.07.0-0\poppler-25.07.0\Library\bin"

INPUT_DIR = Path(r"C:\Users\srima\Desktop\A3_SETS\contract_analysis_project\input_pdfs")
OUTPUT_DIR = Path("C:/Users/srima/Desktop/A3_SETS/contract_analysis_project/output")
OUTPUT_XLSX = OUTPUT_DIR / "ai_risk_report.xlsx"
OUTPUT_CSV = OUTPUT_DIR / "ai_risk_report.csv"
OUTPUT_DIR.mkdir(exist_ok=True)

print("Using Ollama model:", MODEL_NAME)
print(f"Looking for PDFs in: {INPUT_DIR}")


# ========== UNLOCK PDF ===========
def unlock_pdf_bytes(pdf_path, password):
    with open(pdf_path, "rb") as infile:
        reader = PyPDF2.PdfReader(infile)
        if reader.is_encrypted:
            try:
                reader.decrypt(password)
            except:
                print(f"    [Unlock ERROR] Password failed for {pdf_path.name}")
                return None
        writer = PyPDF2.PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        buffer = BytesIO()
        writer.write(buffer)
        buffer.seek(0)
        return buffer


# ========== EXTRACT TEXT (WITH OCR FALLBACK) ===========
def pdf_to_page_texts(pdf_path):
    page_texts = []

    # Try to unlock first
    unlocked_pdf = unlock_pdf_bytes(pdf_path, PDF_PASSWORD)
    if unlocked_pdf is None:
        print(f"  [ERROR] Could not unlock {pdf_path.name}")
        return []

    # Try pdfplumber first (for text-based PDFs)
    try:
        with pdfplumber.open(unlocked_pdf) as pdf:
            for i, page in enumerate(pdf.pages):
                page_text = page.extract_text()
                if page_text and len(page_text.strip()) > 50:
                    page_texts.append((i + 1, page_text))
                    print(f"  [Page {i + 1}] Extracted {len(page_text)} chars via pdfplumber")
                else:
                    print(f"  [Page {i + 1}] No text via pdfplumber, will try OCR")
    except Exception as e:
        print(f"  [Warning] pdfplumber failed on {pdf_path.name}: {e}")

    # If we got good text, return it
    if page_texts and sum(len(t[1]) for t in page_texts) > 200:
        print(f"  ✓ Extracted text successfully from {len(page_texts)} page(s)")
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
        images = convert_from_path(tmp_path, dpi=300, poppler_path=POPPLER_PATH)
        for i, img in enumerate(images):
            ocr_text = pytesseract.image_to_string(img, lang='eng+kor')
            if ocr_text and len(ocr_text.strip()) > 50:
                page_texts.append((i + 1, ocr_text))
                print(f"  [Page {i + 1}] OCR extracted {len(ocr_text)} chars")

        os.unlink(tmp_path)

    except Exception as e:
        print(f"  [ERROR] OCR failed on {pdf_path.name}: {e}")

    return page_texts


# ========== AI RISK ANALYSIS ===========
def analyze_risks_with_ai(page_text, docname, page_num):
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
            print(f"    [No JSON found in model output for page {page_num}]")
            return []

        risks = json.loads(json_match.group())
        for risk in risks:
            risk["document"] = docname
            risk["page"] = page_num
        return risks

    except Exception as e:
        print(f"  [Error] AI failed on {docname} p{page_num}: {e}")
        return []


# ========== MAIN SCRIPT ==============
if __name__ == "__main__":
    all_risks = []
    print("=" * 70)
    print("AI CONTRACT RISK ANALYZER (TEXT + OCR + OLLAMA)")
    print("=" * 70)

    pdf_files = list(INPUT_DIR.glob("*.pdf"))
    print(f"\n[DEBUG] Found {len(pdf_files)} PDF file(s)")

    if not pdf_files:
        print("[ERROR] No PDF files found!")
        exit(1)

    for pdf_file in pdf_files:
        print(f"\n{'=' * 70}")
        print(f"Processing: {pdf_file.name}")
        print(f"{'=' * 70}")

        page_texts = pdf_to_page_texts(pdf_file)

        if not page_texts:
            print("  [SKIPPED] No text could be extracted")
            continue

        found_count = 0
        for page_num, txt in page_texts:
            print(f"\n--- Page {page_num} ({len(txt)} chars) ---")
            print("Preview:")
            print(txt[:400])
            print("---")

            page_risks = analyze_risks_with_ai(txt, pdf_file.name, page_num)
            if page_risks:
                found_count += len(page_risks)
                for hit in page_risks:
                    print(
                        f"  [+] {hit.get('category', '?')} ({hit.get('severity', '?')}): {hit.get('match', '')[:60]}...")
                all_risks.extend(page_risks)
            else:
                print("  [No risks detected by AI on this page]")

        print(f"\n[SUMMARY] {pdf_file.name}: {found_count} risk(s) found")

    # ========== OUTPUT ===========
    if all_risks:
        df = pd.DataFrame(all_risks)
        column_order = [
            "document", "page", "section_heading", "category", "subcategory",
            "severity", "reference", "match", "context", "reason", "remediation_suggestion"
        ]
        df = df[[col for col in column_order if col in df.columns]]
        df.to_excel(OUTPUT_XLSX, index=False)
        df.to_csv(OUTPUT_CSV, index=False, encoding='utf-8-sig')
        print(f"\n✓ Excel: {OUTPUT_XLSX}")
        print(f"✓ CSV: {OUTPUT_CSV}")
        print("\nAll columns for requirement included.")
    else:
        print("\n⚠ No risks detected in any documents.")

    print("\n" + "=" * 70)
    print("ANALYSIS COMPLETE")
    print("=" * 70)
