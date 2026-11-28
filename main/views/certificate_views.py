from io import BytesIO
from reportlab.lib.utils import ImageReader
from .common import *


@login_required
def certificate(request):

    response = HttpResponse(
        content_type='application/pdf'
    )

    response['Content-Disposition'] = (
        'inline; filename="certificate.pdf"'
    )

    p = canvas.Canvas(response, pagesize=A4)

    width, height = A4

    # BORDER
    p.setStrokeColor(colors.darkblue)
    p.setLineWidth(8)
    p.rect(20, 20, width - 40, height - 40)

    p.setStrokeColor(colors.gold)
    p.setLineWidth(3)
    p.rect(35, 35, width - 70, height - 70)

    # LOGO
    logo_path = os.path.join(
        settings.BASE_DIR,
        'main/static/images/logo.png'
    )
    if os.path.exists(logo_path):
        p.drawImage(
            logo_path,
            240,
            720,
            width=120,
            height=120,
            mask='auto'
        )

    # TITLE
    p.setFont("Helvetica-Bold", 34)
    p.setFillColor(colors.darkblue)
    p.drawCentredString(width / 2, 650, "SERTIFIKAT")

    # SUBTITLE
    p.setFont("Helvetica-Bold", 20)
    p.setFillColor(colors.gold)
    p.drawCentredString(width / 2, 620, "MUVAFFAQIYAT SERTIFIKATI")

    # TEXT
    p.setFont("Helvetica", 18)
    p.setFillColor(colors.black)
    p.drawCentredString(
        width / 2,
        560,
        "Ushbu sertifikat quyidagi o'quvchiga taqdim etiladi"
    )

    # USER FULL NAME
    first_name = (request.user.first_name or "").strip()
    last_name = (request.user.last_name or "").strip()
    fullname = f"{first_name} {last_name}".strip() or request.user.username

    p.setFont("Helvetica-BoldOblique", 30)
    p.setFillColor(colors.darkred)
    p.drawCentredString(width / 2, 500, fullname)

    # DESCRIPTION
    p.setFont("Helvetica", 18)
    p.setFillColor(colors.black)
    p.drawCentredString(
        width / 2,
        450,
        "Online testni muvaffaqiyatli yakunlagani uchun"
    )
    p.drawCentredString(
        width / 2,
        420,
        "hamda yuqori bilim va faollik ko'rsatgani uchun"
    )

    # MOTIVATION
    p.setFont("Helvetica-Oblique", 20)
    p.setFillColor(colors.darkblue)
    p.drawCentredString(width / 2, 360, "Bilim olishdan to'xtamang!")

    p.setFont("Helvetica", 16)
    p.drawCentredString(
        width / 2,
        320,
        "Bugungi mehnatingiz ertangi muvaffaqiyatingizdir."
    )

    # DATE
    today = datetime.date.today()
    p.setFont("Helvetica", 14)
    p.drawString(80, 150, f"Sana: {today}")

    # SIGNATURE
    sign_path = os.path.join(
        settings.BASE_DIR,
        'main/static/images/sign.png'
    )
    if os.path.exists(sign_path):
        p.drawImage(
            sign_path,
            420,
            120,
            width=120,
            height=60,
            mask='auto'
        )

    p.line(420, 120, 540, 120)
    p.drawString(440, 100, "Direktor imzosi")

    # QR CODE (in-memory, concurrency-safe)
    qr_url = request.build_absolute_uri("/")
    qr = qrcode.make(qr_url)
    qr_buffer = BytesIO()
    qr.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)
    p.drawImage(
        ImageReader(qr_buffer),
        70,
        40,
        width=80,
        height=80
    )

    # CERTIFICATE ID
    cert_id = f"SFAI-{today}-{request.user.id:04d}"
    p.setFont("Helvetica", 12)
    p.drawString(60, 25, f"Sertifikat ID: {cert_id}")

    # FOOTER
    p.setFont("Helvetica-Bold", 14)
    p.setFillColor(colors.darkblue)
    p.drawCentredString(width / 2, 60, "Stanford EduAI Ta'lim Platformasi")

    p.save()

    return response


@login_required
def student_certificates(request):

    certificates = Certificate.objects.filter(
        user=request.user
    )

    return render(
        request,
        'student_panel/certificates.html',
        {
            'certificates': certificates
        }
    )
