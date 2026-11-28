from django.db import connection
from .common import *


def health_check(request):
    try:
        connection.ensure_connection()
        return JsonResponse({'status': 'ok'})
    except Exception as exc:
        return JsonResponse({'status': 'error', 'detail': str(exc)}, status=503)


def home(request):

    return render(request, 'core/index.html')



def contact_view(request):

    if request.method == 'POST':

        name = request.POST.get('name')

        phone = request.POST.get('phone')

        telegram = request.POST.get('telegram')

        message = request.POST.get('message')

        Contact.objects.create(

            name=name,

            phone=phone,

            telegram=telegram,

            message=message

        )

        return redirect('/contact/')

    return render(
        request,
        'core/contact.html'
    )