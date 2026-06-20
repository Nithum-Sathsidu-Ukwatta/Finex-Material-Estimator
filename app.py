# =============================================================================
# app.py  –  Finex Construction Material Estimator & Quotation Generator
# =============================================================================
# Run with:  python -m streamlit run app.py
# =============================================================================

import os
import json
import streamlit as st
from datetime import datetime
from typing import List

import pandas as pd
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

from pdf_generator import generate_pdf


# ═══════════════════════════════════════════════════════════════════════════════
# Pydantic models for structured AI output
# ═══════════════════════════════════════════════════════════════════════════════

class MaterialItem(BaseModel):
    """A single material line-item returned by the AI."""
    name: str = Field(description="Name of the Finex/Mapei material or product, must match a product from the catalog")
    unit: str = Field(description="Unit of measurement / pack size, e.g. 25 KG, 05 KG, 310 ML, 1 M, etc.")
    unitPrice: float = Field(description="Unit price in Sri Lankan Rupees (LKR) from the product catalog")
    quantity: float = Field(description="Estimated quantity (number of packs/units) required for the project")
    reasoning: str = Field(description="Brief explanation of how the quantity was derived based on coverage rates")


class EstimationResponse(BaseModel):
    """Complete structured response from the AI estimator."""
    materials: List[MaterialItem] = Field(
        description="List of recommended materials with pricing and quantities"
    )
    summaryNotes: str = Field(
        description="Summary of assumptions, coverage rates, and important notes"
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Page configuration
# ═══════════════════════════════════════════════════════════════════════════════

st.set_page_config(
    page_title="Finex Material Estimator",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ═══════════════════════════════════════════════════════════════════════════════
# Custom CSS – Premium dark-theme styling
# ═══════════════════════════════════════════════════════════════════════════════

st.markdown("""
<style>
/* ── Import fonts ─────────────────────────────────────────────────────── */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

/* ── Root variables ───────────────────────────────────────────────────── */
:root {
    --brand-primary: #1565c0;
    --brand-dark: #0d47a1;
    --brand-accent: #42a5f5;
    --brand-glow: rgba(21, 101, 192, 0.35);
    --surface-dark: #0e1117;
    --surface-card: #1a1d23;
    --surface-card-hover: #22262e;
    --text-primary: #e8eaed;
    --text-secondary: #9aa0a6;
    --border-subtle: rgba(255,255,255,0.06);
}

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

/* ── Sidebar ──────────────────────────────────────────────────────────── */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0d1117 0%, #151b25 100%);
    border-right: 1px solid var(--border-subtle);
}
section[data-testid="stSidebar"] .stMarkdown h1,
section[data-testid="stSidebar"] .stMarkdown h2,
section[data-testid="stSidebar"] .stMarkdown h3 {
    color: var(--brand-accent) !important;
}
section[data-testid="stSidebar"] label p,
section[data-testid="stSidebar"] .stMarkdown p {
    color: var(--text-primary) !important;
}

/* ── Cards ────────────────────────────────────────────────────────────── */
.quote-card {
    background: var(--surface-card);
    border: 1px solid var(--border-subtle);
    border-radius: 16px;
    padding: 28px 32px;
    margin-bottom: 20px;
    box-shadow: 0 4px 24px rgba(0,0,0,0.25);
    transition: box-shadow 0.3s ease;
}
.quote-card:hover {
    box-shadow: 0 8px 32px var(--brand-glow);
}

/* ── Header banner ────────────────────────────────────────────────────── */
.quote-header {
    background: linear-gradient(135deg, var(--brand-dark) 0%, var(--brand-primary) 50%, var(--brand-accent) 100%);
    border-radius: 16px;
    padding: 32px 36px;
    margin-bottom: 24px;
    position: relative;
    overflow: hidden;
}
.quote-header::before {
    content: '';
    position: absolute;
    top: -60%; left: -20%;
    width: 140%; height: 200%;
    background: radial-gradient(circle, rgba(255,255,255,0.06) 0%, transparent 70%);
}
.quote-header h1 {
    color: #fff !important; margin: 0; font-size: 1.8rem; font-weight: 700;
    position: relative; z-index: 1;
}
.quote-header p {
    color: rgba(255,255,255,0.8); margin: 4px 0 0 0; font-size: 0.95rem;
    position: relative; z-index: 1;
}

/* ── Meta pills ───────────────────────────────────────────────────────── */
.meta-row {
    display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 20px;
}
.meta-pill {
    background: var(--surface-card);
    border: 1px solid var(--border-subtle);
    border-radius: 12px;
    padding: 12px 20px;
    flex: 1; min-width: 180px;
}
.meta-pill .label { color: var(--text-secondary); font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.08em; }
.meta-pill .value { color: var(--text-primary); font-size: 1.05rem; font-weight: 600; margin-top: 2px; }

/* ── Table styling ────────────────────────────────────────────────────── */
.material-table {
    width: 100%; border-collapse: separate; border-spacing: 0;
    border-radius: 12px; overflow: hidden;
    border: 1px solid var(--border-subtle);
    margin-top: 8px;
}
.material-table thead th {
    background: var(--brand-dark);
    color: #fff; font-weight: 600; font-size: 0.82rem;
    padding: 14px 16px; text-transform: uppercase; letter-spacing: 0.06em;
    border: none;
}
.material-table tbody td {
    padding: 12px 16px; font-size: 0.88rem; color: var(--text-primary);
    border-bottom: 1px solid var(--border-subtle);
}
.material-table tbody tr:nth-child(even) { background: rgba(255,255,255,0.02); }
.material-table tbody tr:hover { background: rgba(21,101,192,0.08); }
.material-table .right { text-align: right; }

/* ── Totals block ─────────────────────────────────────────────────────── */
.totals-block {
    display: flex; flex-direction: column; align-items: flex-end; gap: 6px;
    margin-top: 16px; padding-right: 4px;
}
.total-row {
    display: flex; justify-content: space-between; width: 320px;
    padding: 6px 0; font-size: 0.95rem; color: var(--text-secondary);
}
.total-row .val { font-weight: 600; color: var(--text-primary); }
.total-row.grand {
    background: linear-gradient(90deg, var(--brand-dark), var(--brand-primary));
    border-radius: 10px; padding: 12px 20px; margin-top: 4px;
    color: #fff !important; font-size: 1.1rem;
}
.total-row.grand .val { color: #fff; font-weight: 700; }

/* ── Notes card ───────────────────────────────────────────────────────── */
.notes-card {
    background: rgba(21,101,192,0.06);
    border-left: 4px solid var(--brand-accent);
    border-radius: 0 12px 12px 0;
    padding: 20px 24px;
    margin-top: 24px;
    color: var(--text-secondary);
    font-size: 0.88rem;
    line-height: 1.65;
}
.notes-card h4 { color: var(--brand-accent); margin: 0 0 10px 0; font-size: 0.95rem; }

/* ── Buttons ──────────────────────────────────────────────────────────── */
div.stDownloadButton > button {
    background: linear-gradient(135deg, var(--brand-dark), var(--brand-primary)) !important;
    color: #fff !important;
    border: none !important;
    border-radius: 10px !important;
    padding: 10px 28px !important;
    font-weight: 600 !important;
    transition: all 0.3s ease !important;
}
div.stDownloadButton > button:hover {
    box-shadow: 0 4px 20px var(--brand-glow) !important;
    transform: translateY(-1px);
}

/* ── Catalog preview ──────────────────────────────────────────────────── */
.catalog-badge {
    display: inline-block;
    background: rgba(66,165,245,0.15);
    color: var(--brand-accent);
    border: 1px solid rgba(66,165,245,0.3);
    border-radius: 8px;
    padding: 4px 12px;
    font-size: 0.75rem;
    font-weight: 600;
    margin-top: 8px;
}
</style>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# Product catalog loader
# ═══════════════════════════════════════════════════════════════════════════════

CATALOG_PATH = os.path.join(os.path.dirname(__file__), "data", "products.xlsx")

@st.cache_data
def load_product_catalog() -> pd.DataFrame | None:
    """
    Load the Finex/Mapei product catalog from an Excel file.
    Expected columns (case-insensitive matching):
      ITEM, CODE, DESCRIPTION, PACK SIZE, UNIT PRICE RS., VAT RS.18%, AMOUNT RS.
    Returns a cleaned DataFrame or None if the file is not found.
    """
    if not os.path.exists(CATALOG_PATH):
        return None

    try:
        df = pd.read_excel(CATALOG_PATH)

        # Normalise column names
        col_map = {}
        for col in df.columns:
            lower = str(col).strip().lower()
            if "item" in lower and "code" not in lower:
                col_map[col] = "item"
            elif "code" in lower:
                col_map[col] = "code"
            elif "desc" in lower or "decript" in lower:
                col_map[col] = "description"
            elif "pack" in lower or "size" in lower:
                col_map[col] = "pack_size"
            elif "unit" in lower and "price" in lower:
                col_map[col] = "unit_price"
            elif "vat" in lower:
                col_map[col] = "vat"
            elif "amount" in lower:
                col_map[col] = "amount"

        df = df.rename(columns=col_map)

        # Clean price columns – remove commas, whitespace, dashes
        for price_col in ["unit_price", "vat", "amount"]:
            if price_col in df.columns:
                df[price_col] = (
                    df[price_col]
                    .astype(str)
                    .str.replace(",", "", regex=False)
                    .str.replace(" ", "", regex=False)
                    .str.strip()
                )
                df[price_col] = pd.to_numeric(df[price_col], errors="coerce")

        # Forward-fill description for rows that share the same product
        if "description" in df.columns:
            df["description"] = df["description"].ffill()

        return df

    except Exception as e:
        st.warning(f"⚠️ Could not read product catalog: {e}")
        return None


def catalog_to_prompt_text(df: pd.DataFrame) -> str:
    """Convert the product catalog DataFrame to a text table for the AI prompt."""
    lines = ["ITEM | CODE | DESCRIPTION | PACK SIZE | UNIT PRICE (RS.)"]
    lines.append("-" * 70)
    for _, row in df.iterrows():
        item = row.get("item", "")
        code = row.get("code", "")
        desc = row.get("description", "")
        pack = row.get("pack_size", "")
        price = row.get("unit_price", "")
        if pd.isna(item):
            item = ""
        if pd.isna(code):
            code = ""
        if pd.isna(desc):
            continue
        if pd.isna(pack):
            pack = ""
        price_str = f"{price:,.2f}" if pd.notna(price) and price > 0 else "N/A"
        lines.append(f"{item} | {code} | {desc} | {pack} | {price_str}")
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# API key
# ═══════════════════════════════════════════════════════════════════════════════

def _get_api_key() -> str:
    """Retrieve Gemini/AI Studio API key from Streamlit secrets or env."""
    try:
        return st.secrets["GEMINI_API_KEY"]
    except Exception:
        key = os.environ.get("GEMINI_API_KEY", "")
        return key


api_key = _get_api_key()


# ═══════════════════════════════════════════════════════════════════════════════
# Load catalog at startup
# ═══════════════════════════════════════════════════════════════════════════════

catalog_df = load_product_catalog()


# ═══════════════════════════════════════════════════════════════════════════════
# Sidebar – Project inputs
# ═══════════════════════════════════════════════════════════════════════════════

with st.sidebar:
    st.markdown("## 🏗️ Finex Estimator")
    st.markdown("---")

    # Show catalog status
    if catalog_df is not None:
        st.markdown(
            f'<div class="catalog-badge">✅ Product catalog loaded — {len(catalog_df)} items</div>',
            unsafe_allow_html=True,
        )
    else:
        st.warning(
            f"📂 No product catalog found.\n\n"
            f"Place your Excel file at:\n`data/products.xlsx`\n\n"
            f"The AI will use general knowledge for pricing."
        )

    st.markdown("### Project Details")

    ref_number = st.text_input(
        "📋 Reference Number",
        placeholder="e.g. Q/S/26/464",
        help="Unique quotation reference identifier",
    )
    client_name = st.text_input(
        "👤 Client Name",
        placeholder="e.g. Powernova International Pvt Ltd",
    )
    client_address = st.text_area(
        "📍 Client Address",
        placeholder="e.g. No.14/3B, 1 st Cross Street,\nPagoda,Nugegoda.",
        height=80,
    )
    surface_area = st.number_input(
        "📐 Surface Area (Square Feet)",
        min_value=0.0,
        step=50.0,
        format="%.0f",
        help="Total surface area to be treated",
    )
    project_desc = st.text_area(
        "📝 Project Description",
        placeholder="e.g. Waterproofing for an open concrete roof with parapet walls",
        height=120,
        help="Describe the scope – surface type, exposure, special requirements",
    )

    st.markdown("---")
    generate_btn = st.button(
        "🚀  Generate Estimation",
        type="primary",
        use_container_width=True,
    )

    st.markdown("---")

    # Catalog preview expander
    if catalog_df is not None:
        with st.expander("📦 View Product Catalog", expanded=False):
            search_query = st.text_input("🔍 Search Products", placeholder="Type to filter by name, size, or price...")
            display_df = catalog_df[["description", "pack_size", "unit_price"]].dropna(subset=["description"])
            display_df = display_df.rename(columns={
                "description": "Product",
                "pack_size": "Pack Size",
                "unit_price": "Price (Rs.)",
            })
            
            if search_query:
                # Filter rows where any column contains the search query (case-insensitive)
                mask = display_df.astype(str).apply(lambda x: x.str.contains(search_query, case=False, na=False)).any(axis=1)
                display_df = display_df[mask]
                
            st.dataframe(display_df, use_container_width=True, height=300)

    st.caption("Powered by Google AI Studio · Gemma 4 31B")


# ═══════════════════════════════════════════════════════════════════════════════
# AI estimation logic
# ═══════════════════════════════════════════════════════════════════════════════

SYSTEM_PROMPT_BASE = """\
You are an expert construction material estimator specialising in **Finex / Mapei** \
waterproofing and construction chemical products available in Sri Lanka.

Your task is to:
1. Analyse the user's project description and surface area.
2. Select the most appropriate products for the job from the provided product catalog.
3. Estimate quantities based on industry-standard coverage rates.
4. Use the **exact unit prices from the catalog** — do NOT make up prices.
5. Choose the most cost-effective pack sizes when multiple options exist.

CRITICAL RULES:
- You MUST ONLY use products that exist in the provided product catalog.
- The "unitPrice" in your response must EXACTLY match the catalog price.
- The "name" should match the catalog description.
- The "unit" should match the catalog pack size.
- Always include primers, reinforcement, and finishing coats where applicable.

In your **summaryNotes**, explain:
- Coverage rates used for each material.
- Number of coats assumed.
- Any project-specific assumptions or warnings.
"""

SYSTEM_PROMPT_NO_CATALOG = """\
You are an expert construction material estimator specialising in **Finex / Mapei** \
waterproofing and construction chemical products available in Sri Lanka.

Your task is to:
1. Analyse the user's project description and surface area.
2. Select the most appropriate Finex/Mapei products for the job.
3. Estimate quantities based on industry-standard coverage rates.
4. Provide realistic estimated unit prices in **Sri Lankan Rupees (LKR / Rs.)**.

Product range includes (non-exhaustive):
• Mapelastic A&B, Mapelastic Smart, Mapelastic High Flex
• Primer SN, Fibre Glass Net, Mape Band H
• Mapefill GP, Lamposilex, Mapeflex PU/AC/MS sealants
• Idrostop, Idrocrete, Mapegrout, Planiseal
• Mapecure, Kerapoxy, Ultratop, Novoplan
• Mapefer 1K, Mapenet, Mapetex, Epojet, Eporip

In your **summaryNotes**, explain:
- Coverage rates used for each material.
- Number of coats assumed.
- Any project-specific assumptions or warnings.
"""

USER_PROMPT_TEMPLATE = """\
**Project Details**
- Surface Area: {surface_area:,.0f} square feet
- Description: {project_desc}

{catalog_section}

Please provide the full material estimation as a JSON object with:
- "materials": a list of objects, each with "name" (string), "unit" (string), "unitPrice" (number), "quantity" (number), "reasoning" (string)
- "summaryNotes": a string with your assumptions and notes

Respond ONLY with valid JSON, no markdown, no code fences.
"""


def run_estimation(surface_area: float, project_desc: str) -> EstimationResponse:
    """Call Gemma 4 31B via the google-genai SDK and return structured output."""
    client = genai.Client(api_key=api_key)

    # Build catalog section for the prompt
    if catalog_df is not None:
        catalog_text = catalog_to_prompt_text(catalog_df)
        catalog_section = f"**PRODUCT CATALOG (use ONLY these products and prices):**\n\n{catalog_text}"
        system_prompt = SYSTEM_PROMPT_BASE
    else:
        catalog_section = ""
        system_prompt = SYSTEM_PROMPT_NO_CATALOG

    user_prompt = USER_PROMPT_TEMPLATE.format(
        surface_area=surface_area,
        project_desc=project_desc,
        catalog_section=catalog_section,
    )

    # ── Attempt 1: Use structured output with response_schema ──
    try:
        response = client.models.generate_content(
            model="gemma-4-31b-it",
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                response_schema=EstimationResponse,
                temperature=0.3,
            ),
        )
        result = EstimationResponse.model_validate_json(response.text)
        return result
    except Exception:
        pass  # Fall through to fallback

    # ── Attempt 2: JSON mode without schema constraint ──
    try:
        response = client.models.generate_content(
            model="gemma-4-31b-it",
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                temperature=0.3,
            ),
        )
        result = EstimationResponse.model_validate_json(response.text)
        return result
    except Exception:
        pass  # Fall through to fallback

    # ── Attempt 3: Plain text with manual JSON extraction ──
    response = client.models.generate_content(
        model="gemma-4-31b-it",
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.3,
        ),
    )

    raw = response.text.strip()
    # Strip markdown code fences if present
    if raw.startswith("```"):
        lines = raw.split("\n")
        # Remove first and last fence lines
        lines = [l for l in lines if not l.strip().startswith("```")]
        raw = "\n".join(lines).strip()

    result = EstimationResponse.model_validate_json(raw)
    return result


# ═══════════════════════════════════════════════════════════════════════════════
# Handle generate button
# ═══════════════════════════════════════════════════════════════════════════════

if generate_btn:
    # ── Validation ──
    errors = []
    if not api_key:
        errors.append("⚠️ **API key not found.** Set `GEMINI_API_KEY` in `.streamlit/secrets.toml` or as an environment variable.")
    if not ref_number.strip():
        errors.append("⚠️ Please enter a **Reference Number**.")
    if surface_area <= 0:
        errors.append("⚠️ **Surface Area** must be greater than zero.")
    if not project_desc.strip():
        errors.append("⚠️ Please provide a **Project Description**.")

    if errors:
        for e in errors:
            st.error(e)
    else:
        with st.spinner("🤖  AI is analysing your project and estimating materials… This may take a moment."):
            try:
                result = run_estimation(surface_area, project_desc)
                st.session_state["estimation"] = result
                st.session_state["ref_number"] = ref_number.strip()
                st.session_state["client_name"] = client_name.strip()
                st.session_state["client_address"] = client_address.strip()
                st.session_state["surface_area"] = surface_area
                st.session_state["project_desc"] = project_desc.strip()
                st.session_state["gen_date"] = datetime.now().strftime("%Y-%m-%d")
                st.toast("✅ Estimation generated successfully!", icon="🎉")
            except Exception as exc:
                st.error(f"❌ **API Error:** {exc}")
                st.info("💡 Please check your API key and try again. If the issue persists, the model may be temporarily unavailable.")


# ═══════════════════════════════════════════════════════════════════════════════
# Display quotation
# ═══════════════════════════════════════════════════════════════════════════════

if "estimation" in st.session_state:
    est: EstimationResponse = st.session_state["estimation"]
    ref = st.session_state["ref_number"]
    c_name = st.session_state.get("client_name", "")
    c_address = st.session_state.get("client_address", "")
    area = st.session_state["surface_area"]
    desc = st.session_state["project_desc"]
    gen_date = st.session_state["gen_date"]

    # ── Calculations ──
    materials_data = []
    sub_total = 0.0
    for mat in est.materials:
        amount = mat.quantity * mat.unitPrice
        sub_total += amount
        materials_data.append({
            "name": mat.name,
            "unit": mat.unit,
            "unitPrice": mat.unitPrice,
            "quantity": mat.quantity,
            "amount": amount,
            "reasoning": mat.reasoning,
        })
    vat = sub_total * 0.18
    grand_total = sub_total + vat

    # ── Header ──
    st.markdown(f"""
    <div class="quote-header">
        <h1>📄 Quotation</h1>
        <p>Finex Construction Material Estimation</p>
    </div>
    """, unsafe_allow_html=True)

    # ── Meta pills ──
    st.markdown(f"""
    <div class="meta-row">
        <div class="meta-pill">
            <div class="label">Reference No.</div>
            <div class="value">{ref}</div>
        </div>
        <div class="meta-pill">
            <div class="label">Date</div>
            <div class="value">{gen_date}</div>
        </div>
        <div class="meta-pill">
            <div class="label">Surface Area</div>
            <div class="value">{area:,.0f} sq ft</div>
        </div>
        <div class="meta-pill">
            <div class="label">Project</div>
            <div class="value">{desc[:60]}{"…" if len(desc) > 60 else ""}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Material table ──
    rows_html = ""
    for idx, m in enumerate(materials_data, start=1):
        rows_html += f"""<tr>
<td style="text-align:center;">{idx}</td>
<td>{m['name']}</td>
<td style="text-align:center;">{m['unit']}</td>
<td class="right">{m['quantity']:.2f}</td>
<td class="right">{m['unitPrice']:,.2f}</td>
<td class="right">{m['amount']:,.2f}</td>
</tr>"""

    st.markdown(f"""
<div class="quote-card">
<table class="material-table">
<thead>
<tr>
<th style="width:5%;">No</th>
<th style="width:38%;">Material Description</th>
<th style="width:8%;">Unit</th>
<th style="width:10%; text-align:right;">Qty</th>
<th style="width:17%; text-align:right;">Rate (Rs.)</th>
<th style="width:22%; text-align:right;">Amount (Rs.)</th>
</tr>
</thead>
<tbody>
{rows_html}
</tbody>
</table>

<div class="totals-block">
<div class="total-row">
<span>Sub Total</span>
<span class="val">Rs. {sub_total:,.2f}</span>
</div>
<div class="total-row">
<span>VAT (18%)</span>
<span class="val">Rs. {vat:,.2f}</span>
</div>
<div class="total-row grand">
<span>Grand Total</span>
<span class="val">Rs. {grand_total:,.2f}</span>
</div>
</div>
</div>
    """, unsafe_allow_html=True)

    # ── Summary notes ──
    st.markdown(f"""
    <div class="notes-card">
        <h4>🧠 AI Reasoning &amp; Estimator Assumptions</h4>
        {est.summaryNotes.replace(chr(10), '<br>')}
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Material reasoning expander ──
    with st.expander("📊 Detailed Material Reasoning", expanded=False):
        for m in materials_data:
            st.markdown(f"**{m['name']}** — {m['reasoning']}")

    st.markdown("<br>", unsafe_allow_html=True)

    # ── PDF download ──
    pdf_materials = [
        {"name": m["name"], "unit": m["unit"], "unitPrice": m["unitPrice"], "quantity": m["quantity"]}
        for m in materials_data
    ]

    pdf_buf = generate_pdf(
        ref_number=ref,
        client_name=c_name,
        client_address=c_address,
        date_str=gen_date,
        materials=pdf_materials,
        sub_total=sub_total,
        vat=vat,
        grand_total=grand_total,
        summary_notes=est.summaryNotes,
        surface_area=area,
        project_desc=desc,
    )

    st.download_button(
        label="📥  Download as PDF",
        data=pdf_buf,
        file_name=f"Finex_Quotation_{ref.replace('/', '_')}_{gen_date}.pdf",
        mime="application/pdf",
        use_container_width=True,
    )

else:
    # ── Landing page ──
    st.markdown("""
    <div class="quote-header">
        <h1>🏗️ Finex Material Estimator</h1>
        <p>AI-powered construction material estimation &amp; quotation generator</p>
    </div>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("""
        <div class="quote-card" style="text-align:center;">
            <h3 style="color:#42a5f5;">📝</h3>
            <h4 style="color:#e8eaed;">1. Describe</h4>
            <p style="color:#9aa0a6; font-size:0.85rem;">Enter your project details, surface area, and description in the sidebar.</p>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown("""
        <div class="quote-card" style="text-align:center;">
            <h3 style="color:#42a5f5;">🤖</h3>
            <h4 style="color:#e8eaed;">2. Estimate</h4>
            <p style="color:#9aa0a6; font-size:0.85rem;">Our AI analyses your project and selects the right products with accurate quantities from your catalog.</p>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown("""
        <div class="quote-card" style="text-align:center;">
            <h3 style="color:#42a5f5;">📄</h3>
            <h4 style="color:#e8eaed;">3. Download</h4>
            <p style="color:#9aa0a6; font-size:0.85rem;">Get a professional PDF quotation ready to share with your client.</p>
        </div>
        """, unsafe_allow_html=True)
