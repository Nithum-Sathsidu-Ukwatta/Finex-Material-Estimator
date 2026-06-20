# =============================================================================
# pdf_generator.py
# Generates a quotation PDF perfectly matching the Finex template layout.
# =============================================================================

import io
import os
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm, inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image,
    KeepTogether, KeepInFrame
)

# ---------------------------------------------------------------------------
# Colors
# ---------------------------------------------------------------------------
BANNER_BG = colors.HexColor("#d9e2f3")
BLACK = colors.black

def _currency(value: float) -> str:
    """Format a number as Sri-Lankan Rupees with commas."""
    return f"{value:,.2f}"

def _ordinal_date(date_obj: datetime) -> str:
    """Returns date like '10th June 2026'."""
    day = date_obj.day
    if 4 <= day <= 20 or 24 <= day <= 30:
        suffix = "th"
    else:
        suffix = ["st", "nd", "rd"][day % 10 - 1]
    return f"{day}<sup>{suffix}</sup> {date_obj.strftime('%B %Y')}"

def _build_styles() -> dict:
    base = getSampleStyleSheet()
    
    # Base font is Times-Roman to match the classic formal look
    return {
        "normal": ParagraphStyle(
            "NormalTimes", parent=base["Normal"],
            fontName="Times-Roman", fontSize=10, leading=14, textColor=BLACK
        ),
        "bold": ParagraphStyle(
            "BoldTimes", parent=base["Normal"],
            fontName="Times-Bold", fontSize=10, leading=14, textColor=BLACK
        ),
        "italic": ParagraphStyle(
            "ItalicTimes", parent=base["Normal"],
            fontName="Times-Italic", fontSize=10, leading=14, textColor=BLACK
        ),
        "banner": ParagraphStyle(
            "Banner", parent=base["Normal"],
            fontName="Times-Italic", fontSize=10, leading=14, textColor=BLACK,
            alignment=TA_LEFT
        ),
        "banner_center": ParagraphStyle(
            "BannerCenter", parent=base["Normal"],
            fontName="Times-BoldItalic", fontSize=10, leading=14, textColor=BLACK,
            alignment=TA_CENTER
        ),
        "table_header": ParagraphStyle(
            "TH", parent=base["Normal"],
            fontName="Times-Bold", fontSize=10, leading=12, textColor=BLACK,
            alignment=TA_CENTER
        ),
        "table_cell": ParagraphStyle(
            "TC", parent=base["Normal"],
            fontName="Times-Roman", fontSize=10, leading=12, textColor=BLACK,
            alignment=TA_LEFT
        ),
        "table_cell_center": ParagraphStyle(
            "TCC", parent=base["Normal"],
            fontName="Times-Roman", fontSize=10, leading=12, textColor=BLACK,
            alignment=TA_CENTER
        ),
        "table_cell_right": ParagraphStyle(
            "TCR", parent=base["Normal"],
            fontName="Times-Roman", fontSize=10, leading=12, textColor=BLACK,
            alignment=TA_RIGHT
        ),
    }

# ── public entry-point ──────────────────────────────────────────────────────

def generate_pdf(
    ref_number: str,
    client_name: str,
    client_address: str,
    date_str: str,
    materials: list,
    sub_total: float,
    vat: float,
    grand_total: float,
    summary_notes: str,
    surface_area: float,
    project_desc: str,
) -> io.BytesIO:
    buf = io.BytesIO()
    
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
    )

    styles = _build_styles()
    story: list = []

    # ------------------------------------------------------------------
    # 1. Header Image
    # ------------------------------------------------------------------
    header_path = os.path.join(os.path.dirname(__file__), "assets", "header.png")
    if os.path.exists(header_path):
        story.append(Image(header_path, width=170 * mm, height=35 * mm))
        story.append(Spacer(1, 2 * mm))

    # ------------------------------------------------------------------
    # 2. Meta Block (Left aligned)
    # ------------------------------------------------------------------
    try:
        dt_obj = datetime.strptime(date_str, "%Y-%m-%d")
        display_date = _ordinal_date(dt_obj)
    except:
        display_date = date_str

    meta_data = [
        [Paragraph("<b>Our Ref No</b>", styles["normal"]), Paragraph(f"<b>: {ref_number}</b>", styles["normal"])]
    ]
    meta_table = Table(meta_data, colWidths=[30 * mm, 144 * mm])
    meta_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(meta_table)
    
    # Rest of meta block
    meta_rest = f"<b>{display_date}</b><br/>"
    if client_name:
        meta_rest += f"<b>{client_name}</b><br/>"
    if client_address:
        addr_lines = [f"<b>{line.strip()}</b>" for line in client_address.split('\n') if line.strip()]
        meta_rest += "<br/>".join(addr_lines) + "<br/>"

    story.append(Paragraph(meta_rest, styles["normal"]))
    story.append(Spacer(1, 2 * mm))

    # ------------------------------------------------------------------
    # 3. First Banner (RE:)
    # ------------------------------------------------------------------
    # To get the background color full width of the text area
    banner_text = "<u>RE : &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;QUOTATION FOR SUPPLY OF FINEX PRODUCTS</u>"
    
    banner_data = [[Paragraph(banner_text, styles["banner"])]]
    banner_table = Table(banner_data, colWidths=[174 * mm])
    banner_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BANNER_BG),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(banner_table)
    story.append(Spacer(1, 2 * mm))

    story.append(Paragraph("<i>We thank you very much for your inquiry and please find below our quotation for the same</i>", styles["normal"]))
    story.append(Spacer(1, 2 * mm))

    # ------------------------------------------------------------------
    # 4. Material Table
    # ------------------------------------------------------------------
    # Item | Description | Unit Size | Qty | Unit Price (Rs) | Amount (Rs.)
    col_widths = [12 * mm, 60 * mm, 20 * mm, 12 * mm, 35 * mm, 35 * mm]

    header_row = [
        Paragraph("Item", styles["table_header"]),
        Paragraph("Description", styles["table_header"]),
        Paragraph("Unit<br/>Size", styles["table_header"]),
        Paragraph("Qty", styles["table_header"]),
        Paragraph("Unit Price (Rs)", styles["table_header"]),
        Paragraph("Amount (Rs.)", styles["table_header"]),
    ]
    table_data = [header_row]

    for idx, mat in enumerate(materials, start=1):
        amount = mat["quantity"] * mat["unitPrice"]
        table_data.append([
            Paragraph(str(idx), styles["table_cell_center"]),
            Paragraph(mat["name"], styles["table_cell"]),
            Paragraph(mat["unit"], styles["table_cell_center"]),
            Paragraph(f'{mat["quantity"]:g}', styles["table_cell_center"]),
            Paragraph(_currency(mat["unitPrice"]), styles["table_cell_right"]),
            Paragraph(_currency(amount), styles["table_cell_right"]),
        ])

    # Totals
    table_data.append([
        Paragraph("Sub Total", styles["table_cell_center"]), "", "", "", "",
        Paragraph(_currency(sub_total), styles["table_cell_right"]),
    ])
    table_data.append([
        Paragraph("Add VAT 18%", styles["table_cell_center"]), "", "", "", "",
        Paragraph(_currency(vat), styles["table_cell_right"]),
    ])
    table_data.append([
        Paragraph("Grand Total", styles["table_cell_center"]), "", "", "", "",
        Paragraph(_currency(grand_total), styles["table_cell_right"]),
    ])

    total_rows = len(table_data)
    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)

    # Base Table Style
    tbl_style = [
        # Header formatting
        ("BACKGROUND", (0, 0), (-1, 0), BANNER_BG),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 1, BLACK),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        # Totals span logic
        ("SPAN", (0, total_rows - 3), (4, total_rows - 3)),
        ("SPAN", (0, total_rows - 2), (4, total_rows - 2)),
        ("SPAN", (0, total_rows - 1), (4, total_rows - 1)),
    ]
    tbl.setStyle(TableStyle(tbl_style))
    story.append(tbl)
    story.append(Spacer(1, 3 * mm))

    # ------------------------------------------------------------------
    # 5. Second Banner (VAT Registration)
    # ------------------------------------------------------------------
    vat_banner_data = [[Paragraph("<i>Our VAT Registration No. 114809080 - 7000</i>", styles["banner_center"])]]
    vat_banner_table = Table(vat_banner_data, colWidths=[174 * mm])
    vat_banner_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BANNER_BG),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(vat_banner_table)
    story.append(Spacer(1, 3 * mm))

    # ------------------------------------------------------------------
    # 6. Terms & Conditions Block
    # ------------------------------------------------------------------
    terms_data = [
        [
            Paragraph("Validity", styles["normal"]),
            Paragraph(":- 14 days from today , subject to - stock remaining unsold", styles["normal"])
        ],
        [
            Paragraph("Availability", styles["normal"]),
            Paragraph(":- Ex -stock", styles["normal"])
        ],
        [
            Paragraph("Bank Details", styles["normal"]),
            Paragraph(":- <b>FINEX ENGINEERING (PVT) LTD</b><br/>&nbsp;&nbsp;&nbsp;Commercial Bank<br/>&nbsp;&nbsp;&nbsp;1416327301<br/>&nbsp;&nbsp;&nbsp;Foreign Branch", styles["normal"])
        ],
        [
            Paragraph("Payment & Collection", styles["normal"]),
            Paragraph(":-In full Prior to collection at,<br/>&nbsp;&nbsp;&nbsp;<b>FINEX ENGINEERING (PVT) LTD</b><br/>&nbsp;&nbsp;&nbsp;<b>No : 136 , UDA Industrial Estate,</b><br/>&nbsp;&nbsp;&nbsp;<b>Katuwana Road , Katuwana,</b><br/>&nbsp;&nbsp;&nbsp;<b><u>HOMAGAMA.</u></b>", styles["normal"])
        ]
    ]
    
    terms_tbl = Table(terms_data, colWidths=[40 * mm, 134 * mm])
    terms_tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(terms_tbl)
    story.append(Spacer(1, 2 * mm))

    # ------------------------------------------------------------------
    # 7. Closing & Signature
    # ------------------------------------------------------------------
    story.append(Paragraph("<i>Assuring of you of our best attention , we remain ,..</i>", ParagraphStyle("IndentedItalic", parent=styles["italic"], leftIndent=25 * mm)))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph("<b>Your faithfully,</b>", styles["bold"]))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph("<b>DARSHANA WIJESINGHE</b>", styles["bold"]))
    
    sign_path = os.path.join(os.path.dirname(__file__), "assets", "sign.png")
    if os.path.exists(sign_path):
        story.append(Image(sign_path, width=40 * mm, height=15 * mm, hAlign='LEFT'))
    else:
        story.append(Spacer(1, 15 * mm))

    story.append(Paragraph("<b>ASSISTANT MANAGER- OUTLET MONITERING</b>", styles["bold"]))
    story.append(Paragraph("<b>dm/</b>", styles["bold"]))
    
    story.append(Spacer(1, 3 * mm))

    # ------------------------------------------------------------------
    # 8. Footer Image
    # ------------------------------------------------------------------
    footer_path = os.path.join(os.path.dirname(__file__), "assets", "footer.png")
    if os.path.exists(footer_path):
        story.append(Image(footer_path, width=170 * mm, height=15 * mm))

    # Wrap the entire story in KeepInFrame so it scales down if it exceeds one page
    max_w = doc.width
    max_h = doc.height
    frame = KeepInFrame(max_w, max_h, story, mode='shrink', hAlign='CENTER', vAlign='TOP')

    # Build PDF
    doc.build([frame])
    buf.seek(0)
    return buf
