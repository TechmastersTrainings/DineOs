import io

from reportlab.lib.pagesizes import A5
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


def generate_invoice_pdf(
    *,
    restaurant_name: str,
    branch_name: str,
    gstin: str | None,
    invoice_number: str,
    order_number: str,
    order_type: str,
    currency_code: str,
    items: list[tuple[str, int, str]],
    subtotal: str,
    discount: str,
    service_charge: str,
    cgst: str,
    sgst: str,
    total: str,
    paid: str,
    status: str,
) -> bytes:
    """Generate a printable bright-mode PDF tax receipt styled with the DineOS logo colours."""
    buf = io.BytesIO()
    width, height = A5
    pdf = canvas.Canvas(buf, pagesize=A5)

    # Top logo-orange accent strip (#F05400)
    pdf.setFillColorRGB(0.941, 0.329, 0.0)
    pdf.rect(0, height - 6 * mm, width, 6 * mm, fill=1, stroke=0)

    y = height - 20 * mm
    pdf.setFillColorRGB(0.047, 0.067, 0.094)  # #0C1118
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawCentredString(width / 2, y, restaurant_name)

    y -= 6 * mm
    pdf.setFillColorRGB(0.322, 0.322, 0.357)
    pdf.setFont("Helvetica", 10)
    pdf.drawCentredString(width / 2, y, branch_name)

    if gstin:
        y -= 5 * mm
        pdf.drawCentredString(width / 2, y, f"GSTIN: {gstin}")

    y -= 8 * mm
    pdf.setStrokeColorRGB(0.945, 0.890, 0.847)  # #F1E3D8
    pdf.line(12 * mm, y, width - 12 * mm, y)

    y -= 7 * mm
    pdf.setFillColorRGB(0.047, 0.067, 0.094)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(12 * mm, y, f"Invoice: {invoice_number}")
    pdf.drawRightString(width - 12 * mm, y, f"Status: {status}")

    y -= 5 * mm
    pdf.setFont("Helvetica", 9)
    pdf.drawString(12 * mm, y, f"Order: {order_number} ({order_type})")

    y -= 7 * mm
    pdf.line(12 * mm, y, width - 12 * mm, y)

    y -= 6 * mm
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(12 * mm, y, "Item")
    pdf.drawRightString(width - 35 * mm, y, "Qty")
    pdf.drawRightString(width - 12 * mm, y, f"Amount ({currency_code})")

    y -= 5 * mm
    pdf.setFont("Helvetica", 9)
    for name, qty, line_total in items:
        pdf.drawString(12 * mm, y, name[:32])
        pdf.drawRightString(width - 35 * mm, y, str(qty))
        pdf.drawRightString(width - 12 * mm, y, line_total)
        y -= 5 * mm
        if y < 55 * mm:
            break

    y -= 3 * mm
    pdf.line(12 * mm, y, width - 12 * mm, y)

    def _row(label: str, val: str, bold: bool = False) -> None:
        nonlocal y
        y -= 5.5 * mm
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", 10 if bold else 9)
        pdf.drawString(12 * mm, y, label)
        pdf.drawRightString(width - 12 * mm, y, f"{currency_code} {val}")

    _row("Subtotal", subtotal)
    if discount != "0.00":
        _row("Discount", f"-{discount}")
    if service_charge != "0.00":
        _row("Service Charge", service_charge)
    _row("CGST", cgst)
    _row("SGST", sgst)
    _row("Grand Total", total, bold=True)
    _row("Paid", paid)

    pdf.setFillColorRGB(0.322, 0.322, 0.357)
    pdf.setFont("Helvetica", 8)
    pdf.drawCentredString(width / 2, 16 * mm, "Thank you for dining with us.")
    pdf.setFillColorRGB(0.941, 0.329, 0.0)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawCentredString(width / 2, 11 * mm, "Powered by DineOS  |  Run Smarter. Serve Better.")

    pdf.showPage()
    pdf.save()
    return buf.getvalue()
