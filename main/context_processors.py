from .models import (
LessonAnswer,
MentorNotification
)

def notifications(request):


    if request.user.is_authenticated:

        # User uchun
        unread_count = LessonAnswer.objects.filter(
            question__user=request.user,
            is_read=False
        ).count()

        # Mentor/Admin uchun
        mentor_unread_count = 0

        if (
            request.user.is_staff
            or
            request.user.is_superuser
        ):

            mentor_unread_count = MentorNotification.objects.filter(
                is_read=False
            ).count()

        return {

            'unread_count': unread_count,

            'mentor_unread_count': mentor_unread_count

        }

    return {

        'unread_count': 0,

        'mentor_unread_count': 0

    }
 
