import sys
import re
import glob
import argparse
from collections import defaultdict
from pathlib import Path


# ── extraction ────────────────────────────────────────────────────────────────


def extract_text_from_pdf(path: str, password: str = None) -> str:
    """Extract raw text from a PDF using pdfplumber, with optional password."""
    import pdfplumber

    open_kwargs = {"password": password} if password else {}

    try:
        pages_text = []
        with pdfplumber.open(path, **open_kwargs) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    pages_text.append(text)
        return "\n".join(pages_text)

    except Exception as e:
        error = str(e).lower()
        if "password" in error or "encrypted" in error:
            pwd = input(f"'{path}' is password-protected. Enter password: ")
            return extract_text_from_pdf(path, password=pwd)
        raise


def extract_text_from_image(path: str) -> str:
    """OCR an image using Tesseract (Thai + English)."""
    from PIL import Image, ImageEnhance
    import pytesseract

    img = Image.open(path)
    scale = 3
    img = img.resize((img.width * scale, img.height * scale), Image.LANCZOS)
    img = img.convert("L")
    img = ImageEnhance.Contrast(img).enhance(2.5)

    return pytesseract.image_to_string(img, lang="tha+eng", config="--psm 6")


def extract_text(path: str, password: str = None) -> str:
    ext = path.rsplit(".", 1)[-1].lower()
    if ext == "pdf":
        return extract_text_from_pdf(path, password=password)
    elif ext in ("png", "jpg", "jpeg", "tiff", "bmp"):
        return extract_text_from_image(path)
    else:
        raise ValueError(f"Unsupported file type: .{ext}")


MONTH_ORDER = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
}


def extract_key(filename):
    match = re.search(r"AcctSt_([A-Za-z]{3})(\d{2})", filename)
    if match:
        month = MONTH_ORDER[match.group(1)]
        year = int(match.group(2))
        return (year, month)
    return (0, 0)  # fallback


# ── parsing ───────────────────────────────────────────────────────────────────


def parse_scb_transactions(text: str) -> list[dict]:
    """
    Parse each transaction row and extract: date, time, code, debit, credit.

    Row format:
        DD/MM/YY  HH:MM  CODE  CHANNEL  [debit]  [credit]  balance  description

    OCR normalisation:
        lowercase x / % → X before a digit
        Commas in numbers are stripped before float conversion
    """
    text = re.sub(r"(?<![A-Za-z])[x%](?=\d)", "X", text)

    transactions = []

    row_re = re.compile(
        r"(\d{1,2}/\d{2}/\d{2})"    # group 1: date
        r"\s*\|?\s*"
        r"(\d{1,2}[:.]\d{2})"       # group 2: time
        r"\s*\|?\s*"
        r"([A-Z]+\d+)"              # group 3: CODE
        r"\s*\|?\s*"
        r"([A-Za-z]+)"              # group 4: CHANNEL
        r"([\s\d,.\|]+)",           # group 5: numbers on the line
        re.IGNORECASE,
    )

    num_re = re.compile(r"[\d,]+\.\d{2}")

    for m in row_re.finditer(text):
        code = m.group(3).upper()
        numbers_str = m.group(5)
        nums = [float(n.replace(",", "")) for n in num_re.findall(numbers_str)]

        debit = credit = 0.0
        if nums:
            if code == "X2":
                debit = nums[0]
            elif code == "X1":
                credit = nums[0]

        transactions.append(
            {
                "date": m.group(1),
                "time": m.group(2),
                "code": code,
                "debit": debit,
                "credit": credit,
            }
        )

    return transactions


# ── stats helper ──────────────────────────────────────────────────────────────


def compute_stats(transactions: list[dict]) -> dict:
    """Aggregate transaction list into {code: {count, total}} dict."""
    stats = defaultdict(lambda: {"count": 0, "total": 0.0})
    for t in transactions:
        code = t["code"]
        amount = t["credit"] if t["credit"] else t["debit"]
        stats[code]["count"] += 1
        stats[code]["total"] += amount
    return stats


# ── report ────────────────────────────────────────────────────────────────────

LABELS = {
    "X1": ("🟢", "Transfer IN"),
    "X2": ("🔴", "Transfer OUT"),
}

W = 62
DIVIDER = "─" * W
DIVIDER_DBL = "═" * W


def _print_stats_rows(stats: dict) -> float:
    """Print X1/X2 rows and return net change."""
    net = 0.0
    for code in sorted(stats):
        emoji, label = LABELS.get(code, ("  ", code))
        count = stats[code]["count"]
        total = stats[code]["total"]
        sign = +1 if code == "X1" else -1
        net += sign * total
        print(f"  {emoji} {code:<4}  {label:<18}  {count:>5}  {total:>18,.2f}")
    return net


def print_file_summary(filename: str, transactions: list[dict]) -> None:
    """Print a summary block for a single file."""
    stats = compute_stats(transactions)
    total_txn = sum(s["count"] for s in stats.values())

    label = Path(filename).name
    print()
    print(DIVIDER)
    print(f"  📄 {label}")
    print(DIVIDER)
    print(f"  {'Code':<5}    {'Description':<13}  {'Times':>10}  {'Total (THB)':>18}")
    print(DIVIDER)

    net = _print_stats_rows(stats)

    print(DIVIDER)
    print(f"  {'Total Transactions':<27}  {total_txn:>5}")
    net_sign = "+" if net >= 0 else ""
    print(f"  {'Net Change':<29}  {net_sign + f'{net:,.2f}':>23}")


def print_grand_total(all_transactions: list[dict], file_count: int) -> None:
    """Print combined totals across all files."""
    stats = compute_stats(all_transactions)
    total_txn = sum(s["count"] for s in stats.values())

    print()
    print(DIVIDER_DBL)
    print(f"{'📊  GRAND TOTAL  ( ' + str(file_count) + ' files )':^{W}}")
    print(DIVIDER_DBL)
    print(f"  {'Code':<5}    {'Description':<13}  {'Times':>10}  {'Total (THB)':>18}")
    print(DIVIDER_DBL)

    net = _print_stats_rows(stats)

    print(DIVIDER_DBL)
    print(f"  {'Total Transactions':<27}  {total_txn:>5}")
    net_sign = "+" if net >= 0 else ""
    print(f"  {'Net Change':<29}  {net_sign + f'{net:,.2f}':>23}")
    print(DIVIDER_DBL)
    print()


# ── main ─────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(description="SCB Bank Statement Code Counter")
    parser.add_argument("files", nargs="+", help="One or more PDF or image files")
    parser.add_argument("-p", "--password", default=None, help="PDF password (applied to all files)")
    parser.add_argument("-t", "--total", action="store_true", dest="total", help="Display only grand total")
    parser.set_defaults(total=False)
    args = parser.parse_args()
    
    is_total = args.total
    
    # Expand wildcards manually — needed on Windows
    expanded = []
    for pattern in args.files:
        matches = glob.glob(pattern)
        if matches:
            matches.sort(key=extract_key)
            expanded.extend(matches)
        else:
            expanded.append(pattern)

    if not expanded:
        print("⚠  No files matched the given pattern(s).")
        sys.exit(1)

    all_transactions = []
    processed = 0

    for file_path in expanded:
        print(f"⏳ Processing: {file_path} ...", end=" ", flush=True)

        try:
            text = extract_text(file_path, password=args.password)
            transactions = parse_scb_transactions(text)
        except Exception as e:
            print(f"\n  ⚠  Skipped — {e}")
            continue

        if not transactions:
            print(f"\n  ⚠  No transactions found in {file_path}")
            continue

        print("done")
        all_transactions.extend(transactions)
        processed += 1

        # Per-file summary (only shown when processing multiple files)
        if len(expanded) > 1 and not is_total:
            print_file_summary(file_path, transactions)

    if not all_transactions:
        print("\n⚠  No transactions found across all files.")
        sys.exit(1)

    # Grand total (always shown)
    print_grand_total(all_transactions, processed)

    return all_transactions


if __name__ == "__main__":
    main()
