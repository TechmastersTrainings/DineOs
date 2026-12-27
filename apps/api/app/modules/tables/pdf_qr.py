import io

import qrcode
from reportlab.lib.pagesizes import A5
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


def generate_table_qr_pdf(
    *,
    restaurant_name: str,
    branch_name: str,
    table_number: str,
    table_label: str | None,
    capacity: int,
    scan_url: str,
) -> bytes:
    """Generate a clean, printable bright-mode table QR card PDF."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=2,
    )
    qr.add_data(scan_url)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="#0F172A", back_color="#FFFFFF")

    img_buf = io.BytesIO()
    qr_img.save(img_buf, format="PNG")
    img_buf.seek(0)

    pdf_buf = io.BytesIO()
    width, height = A5
    pdf = canvas.Canvas(pdf_buf, pagesize=A5)

    # Refined bright-mode card border
    pdf.setStrokeColorRGB(0.898, 0.906, 0.922)  # #E5E7EB
    pdf.setLineWidth(1.5)
    pdf.roundRect(12 * mm, 12 * mm, width - 24 * mm, height - 24 * mm, 4 * mm)

    # Signature exact logo orange top accent bar (#F05400)
    pdf.setFillColorRGB(0.941, 0.329, 0.0)
    pdf.rect(12 * mm, height - 16 * mm, width - 24 * mm, 4 * mm, fill=1, stroke=0)

    # Header text
    pdf.setFillColorRGB(0.047, 0.067, 0.094)  # #0C1118
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawCentredString(width / 2, height - 34 * mm, restaurant_name)

    pdf.setFillColorRGB(0.322, 0.322, 0.357)  # #52525B
    pdf.setFont("Helvetica", 11)
    pdf.drawCentredString(width / 2, height - 42 * mm, branch_name)

    # Table identifier
    pdf.setFillColorRGB(0.941, 0.329, 0.0)  # #F05400
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawCentredString(width / 2, height - 56 * mm, "SCAN TO VIEW MENU & ORDER")

    pdf.setFillColorRGB(0.090, 0.169, 0.302)
    pdf.setFont("Helvetica-Bold", 24)
    title = f"Table {table_number}"
    pdf.drawCentredString(width / 2, height - 67 * mm, title)

    subtitle_parts = []
    if table_label:
        subtitle_parts.append(table_label)
    subtitle_parts.append(f"Seats {capacity}")
    pdf.setFillColorRGB(0.392, 0.455, 0.545)
    pdf.setFont("Helvetica", 10)
    pdf.drawCentredString(width / 2, height - 74 * mm, " | ".join(subtitle_parts))

    # QR matrix
    qr_size = 68 * mm
    pdf.drawImage(
        ImageReader(img_buf),
        (width - qr_size) / 2,
        height - 150 * mm,
        width=qr_size,
        height=qr_size,
        preserveAspectRatio=True,
    )

    # Footer branding
    pdf.setFillColorRGB(0.392, 0.455, 0.545)
    pdf.setFont("Helvetica", 8)
    pdf.drawCentredString(width / 2, 27 * mm, "No app or account required. Secure table session.")

    pdf.setFillColorRGB(0.090, 0.169, 0.302)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawCentredString(width / 2, 20 * mm, "Powered by DineOS  |  Run Smarter. Serve Better.")

    pdf.showPage()
    pdf.save()
    return pdf_buf.getvalue()
