import os
import re
import csv
from datetime import datetime

import streamlit as st
from PIL import Image
import pytesseract
import pdfplumber


CATEGORY_KEYWORDS = {
    "Food & Dining": ["restaurant", "cafe", "coffee", "diner", "kitchen", "grill", "pizza", "bar"],
    "Groceries": ["market", "grocery", "supermarket", "foods", "mart"],
    "Transport": ["uber", "lyft", "taxi", "fuel", "gas station", "petrol", "parking"],
    "Utilities": ["electric", "water", "internet", "phone", "utility", "utilities"],
    "Office Supplies": ["office", "supplies", "stationery", "print"],
    "Software": ["subscription", "software", "saas", "license"],
    "Travel": ["hotel", "airlines", "airways", "flight", "resort"],
}


def extract_text(uploaded_file):
    name = uploaded_file.name.lower()
    if name.endswith(".pdf"):
        text = ""
        with pdfplumber.open(uploaded_file) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                text += page_text + "\n"
        return text
    else:
        image = Image.open(uploaded_file)
        return pytesseract.image_to_string(image)


def find_amount(text):
    lines = text.splitlines()
    money_pattern = r"\d+(?:,\d{3})*\.\d{2}"
    candidates = []
    for line in lines:
        if re.search(r"total|amount due|balance|grand total", line, re.IGNORECASE):
            matches = re.findall(money_pattern, line)
            candidates.extend(matches)
    if not candidates:
        candidates = re.findall(money_pattern, text)
    if not candidates:
        return "Not found"

    def to_float(s):
        s = re.sub(r"[^\d.,]", "", s)
        s = s.replace(",", "")
        try:
            return float(s)
        except ValueError:
            return 0.0

    return max(candidates, key=to_float).strip()


def find_date(text):
    patterns = [
        r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
        r"\b\d{4}[/-]\d{1,2}[/-]\d{1,2}\b",
        r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4}\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(0)
    return "Not found"


def find_vendor(text):
    for line in text.splitlines():
        clean = line.strip()
        if clean and len(clean) > 2 and not re.match(r"^\W+$", clean):
            return clean
    return "Not found"


def guess_category(text):
    lower_text = text.lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw in lower_text:
                return category
    return "Uncategorized"


st.set_page_config(page_title="Receipt & Invoice Extractor", page_icon="🧾")

st.title("🧾 Receipt & Invoice Extractor")
st.write(
    "Upload a photo of a receipt, or a PDF invoice. "
    "This tool automatically pulls out the vendor, date, amount, and category "
    "so you don't have to type it in by hand."
)

if "history" not in st.session_state:
    st.session_state.history = []

uploaded_file = st.file_uploader(
    "Upload receipt or invoice (image or PDF)",
    type=["png", "jpg", "jpeg", "pdf"],
)

if uploaded_file is not None:
    if st.button("Extract Data", type="primary"):
        with st.spinner("Reading document..."):
            text = extract_text(uploaded_file)
            vendor = find_vendor(text)
            date = find_date(text)
            amount = find_amount(text)
            category = guess_category(text)

        st.success("Done!")
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Vendor", vendor)
            st.metric("Date", date)
        with col2:
            st.metric("Amount", amount)
            st.metric("Category", category)

        st.session_state.history.append(
            {
                "File": uploaded_file.name,
                "Vendor": vendor,
                "Date": date,
                "Amount": amount,
                "Category": category,
                "Processed At": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

if st.session_state.history:
    st.subheader("History (this session)")
    st.dataframe(st.session_state.history, use_container_width=True)

    csv_lines = ["File,Vendor,Date,Amount,Category,Processed At"]
    for row in st.session_state.history:
        csv_lines.append(
            f'{row["File"]},{row["Vendor"]},{row["Date"]},{row["Amount"]},{row["Category"]},{row["Processed At"]}'
        )
    st.download_button(
        "Download all results as CSV",
        data="\n".join(csv_lines),
        file_name="results.csv",
        mime="text/csv",
    )
