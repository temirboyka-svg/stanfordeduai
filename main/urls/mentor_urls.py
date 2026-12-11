from django.urls import path
from main.views.mentor_views import (
    mentor_dashboard,
    my_students,
    student_profile,
    mentor_questions,
    answer_question,
    mentor_notifications,
    mentor_reward_approvals,
    approve_teacher_reward,
    mentor_penalty_approvals,
    approve_teacher_penalty,
)
from main.views.assignment_views import (
    mentor_assignments,
    mentor_assignment,
)

urlpatterns = [
    path('mentor-dashboard/', mentor_dashboard, name='mentor_dashboard'),
    path('mentor-dashboard/rewards/', mentor_reward_approvals, name='mentor_reward_approvals'),
    path('mentor-dashboard/rewards/<int:reward_id>/approve/', approve_teacher_reward, name='approve_teacher_reward'),
    path('mentor-dashboard/penalties/', mentor_penalty_approvals, name='mentor_penalty_approvals'),
    path('mentor-dashboard/penalties/<int:penalty_id>/approve/', approve_teacher_penalty, name='approve_teacher_penalty'),
    path('my-students/', my_students, name='my_students'),
    path('mentor/student/<int:user_id>/', student_profile, name='student_profile'),
    path('mentor-dashboard/assignments/', mentor_assignments, name='mentor_assignments'),
    path('mentor-dashboard/assignment/<int:id>/', mentor_assignment, name='mentor_assignment'),
    path('mentor-dashboard/questions/', mentor_questions, name='mentor_questions'),
    path('mentor-dashboard/question/<int:id>/', answer_question, name='answer_question'),
    path('mentor-notifications/', mentor_notifications, name='mentor_notifications'),
]
