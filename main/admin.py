from django.contrib import admin

from .models import Result, Contact
from .models import Course
from .models import Lesson
from .models import LessonProgress
from .models import UserProfile
from .models import LessonAnswer
from .models import MentorStudent
from .models import ChatAttachment
from .models import CourseEnrollment
from .models import ClassSchedule
from .models import TeacherRecognitionReward
from .models import TeacherManualPenalty

from .models import (
    LessonQuestion,
    LessonMaterial,
    Assignment,
    MentorNotification,
    AssignmentSubmission,
    AssignmentReply,

)

@admin.register(LessonQuestion)
class LessonQuestionAdmin(admin.ModelAdmin):


    list_display = (
        'id',
        'user',
        'lesson',
        'status',
        'created_at'
    )

    list_filter = (
        'status',
        'created_at'
    )

    search_fields = (
        'question',
        'user__username'
    )


admin.site.register(LessonMaterial)
admin.site.register(UserProfile)
admin.site.register(Result)
admin.site.register(Contact)
admin.site.register(Course)
admin.site.register(MentorStudent)
admin.site.register(ChatAttachment)

admin.site.register(Lesson)

admin.site.register(LessonProgress)


admin.site.register(LessonAnswer)

admin.site.register(MentorNotification)
admin.site.register(TeacherRecognitionReward)
admin.site.register(TeacherManualPenalty)

@admin.register(AssignmentSubmission)
class AssignmentSubmissionAdmin(admin.ModelAdmin):


    list_display = (
        'id',
        'assignment',
        'student',
        'score',
        'created_at'
    )

    list_filter = (
        'assignment',
        'score',
        'created_at'
    )

    search_fields = (
        'student__username',
        'message'
    )


@admin.register(AssignmentReply)
class AssignmentReplyAdmin(admin.ModelAdmin):


    list_display = (
        'id',
        'submission',
        'mentor',
        'score',
        'created_at'
    )

    list_filter = (
        'score',
        'created_at'
    )

    search_fields = (
        'mentor__username',
        'message'
    )



@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):


    list_display = (
        'title',
        'lesson',
        'score',
        'level'
    )

    list_filter = (
        'lesson',
        'level'
    )

    search_fields = (
        'title',
    )




admin.site.register(CourseEnrollment)
admin.site.register(ClassSchedule)


