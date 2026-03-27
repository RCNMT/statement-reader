# Bank Statement Code Counter

Reads SCB bank statement PDFs or images and counts **X1 (Transfer IN)** and **X2 (Transfer OUT)** transactions, showing per-file summaries and a combined grand total.

---

## Requirements

- Python 3.10+
- Tesseract OCR (for image files)

---

## Installation

### 1. Install Python libraries

```bash
pip install -r requirements.txt
```

### 2. Install Tesseract OCR

Tesseract is only needed if you process **image files** (PNG, JPG).  
PDF files work without it.

| OS | Command |
|----|---------|
| Ubuntu / Debian | `sudo apt-get install tesseract-ocr tesseract-ocr-tha` |
| macOS | `brew install tesseract tesseract-lang` |
| Windows | Download installer from https://github.com/UB-Mannheim/tesseract/wiki then add to PATH |

---

## Usage

```bash
# Single file
python main.py AcctSt_Jan26.pdf

# Multiple files
python main.py AcctSt_Jan26.pdf AcctSt_Feb26.pdf AcctSt_Mar26.pdf

# Wildcard
python main.py AcctSt_*.pdf

# Password-protected PDF
python main.py AcctSt_Jan26.pdf --password mysecret

# Wildcard + password
python main.py AcctSt_*.pdf --password mysecret

# Image file (requires Tesseract)
python main.py statement.png
```

---

## Example Output

```
⏳ Processing: AcctSt_Jan26.pdf ... done

══════════════════════════════════════════════════════════════ 
                 📊  GRAND TOTAL  ( 1 files )
══════════════════════════════════════════════════════════════ 
  Code     Description         Times         Total (THB)       
══════════════════════════════════════════════════════════════ 
  🟢 X1    Transfer IN           547          104,763.00        
  🔴 X2    Transfer OUT          152          106,415.53       
══════════════════════════════════════════════════════════════ 
  Total Transactions             699
  Net Change                                   -1,652.53       
══════════════════════════════════════════════════════════════ 
```