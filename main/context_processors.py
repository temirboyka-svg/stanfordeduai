from .models import (
LessonAnswer,
MentorNotification
)

def notifications(request):


    if request.user.is_authenticated:
        profile = getattr(request.user, 'userprofile', None)
        role = 'admin' if request.user.is_superuser else (
            profile.role if profile else 'student'
        )

        # User uchun
        unread_count = LessonAnswer.objects.filter(
            question__user=request.user,
            is_read=False
        ).count()

        # Admin, o'qituvchi va mentor uchun yangi savollar
        mentor_unread_count = (
            MentorNotification.objects.filter(is_read=False).count()
            if role in ('admin', 'teacher', 'mentor')
            else 0
        )

        return {

            'unread_count': unread_count,

            'mentor_unread_count': mentor_unread_count,

            'role_panel_template': {
                'admin': 'admin_panel/dashboard.html',
                'teacher': 'teacher_panel/teacher_base.html',
                'mentor': 'mentor_panel/mentor_base.html',
                'student': 'student_panel/student_base.html',
            }[role],

        }

    return {

        'unread_count': 0,

        'mentor_unread_count': 0

    }
 
