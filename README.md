# CONTRACT RISK ASSESSMENT

AI-powered contract analysis system for detecting toxic clauses in industrial and EPC procurement documents.

##  Performance Summary

- **Recall Score:** 80% (16/20 requirements detected)
- **Total Risks Found:** 1,270 across 14 contracts
- **Top Categories:** Indemnity (467), Termination (390), Warranty (259), Liquidated Damages (62)

##  What This Does

Automatically analyzes contract PDFs to identify risky clauses and provides remediation suggestions. Detects issues like uncapped indemnity, unilateral termination rights, and excessive warranty obligations.

##  Project Structure
```
contract_risk_assessment/
├── input_pdfs/ # Contract PDFs to analyze
├── output/ # Generated reports
│ ├── ai_risk_report.xlsx # 1,270 detected risks
│ └── recall_evaluation_results.csv # 80% performance score
├── scripts/
│ ├── run_risk_poc.py # Main script
│ └── evaluate_recall.py # Performance evaluator
├── reference/ # Ground truth dataset 
├── requirements.txt # Python dependencies
└── README.md 
```



## Installation

### Prerequisites
- Python 3.10+
- Tesseract OCR
- Poppler (for PDF processing)
- Ollama (local LLM)

### Setup

Clone repository
git clone https://github.com/a3ai-engineering/contract_risk_assessment.git
cd contract_risk_assessment

Create virtual environment
python -m venv .venv
..venv\Scripts\activate # Windows

Install Python dependencies
pip install -r requirements.txt



### Additional System Requirements

1. **Tesseract OCR**
   - Download: https://github.com/UB-Mannheim/tesseract/wiki
   - Install to: `C:\Program Files\Tesseract-OCR\`

2. **Poppler**
   - Download: https://github.com/oschwartz10612/poppler-windows/releases
   - Extract to a folder

3. **Ollama**
   - Download: https://ollama.ai/
   - Install and run: `ollama pull llama3:8b`

##  Usage

### Run Contract Analysis

Activate virtual environment
..venv\Scripts\activate

Run main analysis
python scripts/run_risk_poc.py

Output: output/ai_risk_report.xlsx
text

### Evaluate Performance

Run recall evaluation
python scripts/evaluate_recall.py

Output: output/recall_evaluation_results.csv
text

## Results

**Strengths:**
-  100% detection on standard legal risks (Indemnity, Liability, Termination)
-  Actionable remediation suggestions for each risk
- Processes multiple contracts in batch
-  OCR support for scanned PDFs



##  Output Format

**ai_risk_report.xlsx** columns:
- `document` - Source PDF filename
- `page` - Page number
- `section_heading` - Clause title
- `category` - Risk type (Indemnity, Liability, etc.)
- `subcategory` - Specific risk (Uncapped, Unilateral, etc.)
- `severity` - High/Medium/Low
- `match` - Exact risky text from contract
- `context` - Risk explanation
- `reason` - Why it's risky for supplier
- `remediation_suggestion` - How to fix/negotiate

##  Tech Stack

- **Python 3.10+** - Core language
- **pdfplumber** - PDF text extraction
- **PyPDF2** - PDF manipulation
- **pytesseract** - OCR for scanned PDFs
- **pdf2image** - PDF to image conversion
- **pandas** - Data processing
- **Ollama (llama3:8b)** - Local LLM for risk analysis
- **CUDA** - GPU acceleration (NVIDIA RTX 5080)

##  Evaluation Methodology

**Recall Formula:**
Recall = (True Positives / Total Ground Truth) × 100
= (16 / 20) × 100
= 80.00%
