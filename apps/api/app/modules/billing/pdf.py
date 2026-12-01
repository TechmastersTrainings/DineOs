"""Zero-dependency PDF 1.4 invoice generator for DineOS GST bills."""

from datetime import datetime


def _pdf_escape(text: str) -> str:
    safe = text.encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def render_invoice_pdf(
    *,
    hotel_name: str,
    branch_name: str | None,
    gstin: str | None,
    invoice_number: str,
    table_number: str,
    payment_method: str,
    customer_name: str | None,
    customer_whatsapp: str | None,
    created_at: datetime,
    line_items: list[dict],
    subtotal_amount: float,
    cgst_amount: float,
    sgst_amount: float,
    total_amount: float,
) -> bytes:
    """Render a crisp A4 PDF receipt with the hotel/restaurant name and itemized GST bill."""
    cmds: list[str] = []

    def text_line(x: int, y: int, text: str, font: str = "F1", size: int = 10) -> None:
        cmds.append(f"BT /{font} {size} Tf 1 0 0 1 {x} {y} Tm ({_pdf_escape(text)}) Tj ET")

    def hline(y: int, x1: int = 48, x2: int = 547) -> None:
        cmds.append(f"0.6 w {x1} {y} m {x2} {y} l S")

    y = 785
    text_line(48, y, hotel_name.upper(), font="F2", size=20)
    y -= 18
    sub_hdr = branch_name or "Main Branch"
    if gstin:
        sub_hdr += f"  |  GSTIN: {gstin}"
    text_line(48, y, sub_hdr, font="F1", size=10)
    y -= 14
    hline(y)

    y -= 20
    text_line(48, y, f"TAX INVOICE: {invoice_number}", font="F2", size=12)
    text_line(380, y, f"Date: {created_at.strftime('%d-%b-%Y %I:%M %p')}", font="F1", size=10)
    y -= 16
    text_line(48, y, f"Table: {table_number}", font="F1", size=10)
    text_line(220, y, f"Payment Mode: {payment_method.replace('_', ' ')}", font="F1", size=10)
    if customer_name or customer_whatsapp:
        y -= 16
        guest_line = f"Guest: {customer_name or 'Guest'}"
        if customer_whatsapp:
            guest_line += f"  |  WhatsApp: {customer_whatsapp}"
        text_line(48, y, guest_line, font="F1", size=10)

    y -= 14
    hline(y)
    y -= 16
    text_line(48, y, "Item", font="F2", size=10)
    text_line(340, y, "Qty", font="F2", size=10)
    text_line(400, y, "Rate (Rs)", font="F2", size=10)
    text_line(480, y, "Amount (Rs)", font="F2", size=10)
    y -= 8
    hline(y)

    for it in line_items:
        y -= 18
        if y < 120:
            break
        name = str(it.get("item_name", "Item"))[:44]
        qty = int(it.get("quantity", 1))
        unit = float(it.get("unit_price", 0.0))
        line_tot = float(it.get("line_total", 0.0))
        text_line(48, y, name, font="F1", size=10)
        text_line(345, y, str(qty), font="F1", size=10)
        text_line(405, y, f"{unit:.2f}", font="F1", size=10)
        text_line(485, y, f"{line_tot:.2f}", font="F1", size=10)

    y -= 14
    hline(y)
    y -= 18
    text_line(360, y, "Subtotal:", font="F1", size=10)
    text_line(485, y, f"Rs {subtotal_amount:.2f}", font="F1", size=10)
    y -= 16
    text_line(360, y, "CGST (2.5%):", font="F1", size=10)
    text_line(485, y, f"Rs {cgst_amount:.2f}", font="F1", size=10)
    y -= 16
    text_line(360, y, "SGST (2.5%):", font="F1", size=10)
    text_line(485, y, f"Rs {sgst_amount:.2f}", font="F1", size=10)
    y -= 10
    hline(y, x1=350, x2=547)
    y -= 18
    text_line(360, y, "TOTAL PAID:", font="F2", size=12)
    text_line(480, y, f"Rs {total_amount:.2f}", font="F2", size=12)

    y -= 32
    text_line(48, y, f"Thank you for dining with {hotel_name}!", font="F2", size=10)
    y -= 14
    text_line(48, y, "Powered by DineOS • Techmasters Innovations Pvt Ltd", font="F1", size=8)

    stream = "\n".join(cmds).encode("latin-1")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        b"6 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >> endobj\n",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    pdf.extend(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(pdf)
