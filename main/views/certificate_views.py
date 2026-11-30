from io import BytesIO
from reportlab.lib.utils import ImageReader
from .common import *
from main.services.certificate_service import get_course_certificate_status
from main.models import Certificate, Course


def _build_certificate_id(user, course):
    today = datetime.date.today()
    unique_token = uuid.uuid4().hex[:8].upper()
    return f"SFAI-{today:%Y%m%d}-{user.id:04d}-{course.id:04d}-{unique_token}"


@login_required
def certificate(request, course_id=None):
    if course_id is None:
        eligible_enrollment = CourseEnrollment.objects.filter(
            student=request.user,
            status='approved',
        ).select_related('course').first()
        if eligible_enrollment:
            course_id = eligible_enrollment.course_id
        else:
            messages.error(
                request,
                "Sertifikat olish uchun avval kursga yoziling va tasdiqlanishini kuting.",
            )
            return redirect('student_certificates')

    course = get_object_or_404(Course, id=course_id)
    status = get_course_certificate_status(request.user, course)
    if not status["eligible"]:
        messages.error(
            request,
            "Sertifikat hali berish shartlariga mos kelmadi.",
        )
        return redirect('course_detail', course_id=course.id)

    certificate_record, _ = Certificate.objects.get_or_create(
        user=request.user,
        course=course,
        defaults={
            "certificate_id": _build_certificate_id(request.user, course),
            "score": status["score"],
            "reward_points": 10,
        },
    )
    if certificate_record.score != status["score"]:
        certificate_record.score = status["score"]
        certificate_record.save(update_fields=["score"])
    if certificate_record.reward_points != 10:
        certificate_record.reward_points = 10
        certificate_record.save(update_fields=["reward_points"])

    response = HttpResponse(
        content_type='application/pdf'
    )

    response['Content-Disposition'] = (
        f'inline; filename="Stanford-School-{certificate_record.certificate_id}.pdf"'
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
    p.drawCentredString(width / 2, 620, "STANFORD SCHOOL")
    p.setFont("Helvetica", 15)
    p.drawCentredString(width / 2, 592, "MUVAFFAQIYATLI KURSNI YAKUNLASH SERTIFIKATI")

    # TEXT
    p.setFont("Helvetica", 18)
    p.setFillColor(colors.black)
    p.drawCentredString(
        width / 2,
        560,
        "Ushbu sertifikat quyidagi o'quvchiga berildi"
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
        f"Yo'nalish: {course.title}"
    )
    p.drawCentredString(
        width / 2,
        420,
        f"Fan: {(course.description or 'Umumiy ta’lim')[:90]}"
    )
    p.setFont("Helvetica-Bold", 18)
    p.drawCentredString(
        width / 2,
        390,
        f"Umumiy natija: {status['score']:.1f}%"
    )
    p.setFont("Helvetica", 14)
    p.drawCentredString(
        width / 2,
        365,
        "Sertifikat rag‘bat balli: +10"
    )

    # MOTIVATION
    p.setFont("Helvetica-Oblique", 20)
    p.setFillColor(colors.darkblue)
    p.drawCentredString(width / 2, 360,     "Stanford School a'zosi")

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
    qr_url = request.build_absolute_uri(
        f"/certificate/verify/{certificate_record.certificate_id}/"
    )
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
    p.setFont("Helvetica", 12)
    p.drawString(
        60,
        25,
        f"Sertifikat ID: {certificate_record.certificate_id}",
    )

    # FOOTER
    p.setFont("Helvetica-Bold", 14)
    p.setFillColor(colors.darkblue)
    p.drawCentredString(width / 2, 60, "Stanford EduAI Ta'lim Platformasi")

    p.save()

    return response


def certificate_verify(request, certificate_id):
    certificate_record = get_object_or_404(
        Certificate,
        certificate_id=certificate_id,
    )
    return render(
        request,
        'core/certificate_verify.html',
        {
            'certificate': certificate_record,
        },
    )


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
