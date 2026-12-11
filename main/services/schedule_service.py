from datetime import datetime, time, timedelta

from django.utils import timezone

from main.models import Assignment, AssignmentSubmission


PERIOD_TIMES = {
    1: (time(8, 0), time(8, 45)),
    2: (time(8, 50), time(9, 35)),
    3: (time(9, 40), time(10, 25)),
    4: (time(10, 30), time(11, 15)),
    5: (time(11, 35), time(12, 20)),
    6: (time(12, 25), time(13, 10)),
    7: (time(13, 30), time(14, 15)),
    8: (time(14, 30), time(15, 15)),
}


def next_weekday_date(weekday, start_date=None):
    start_date = start_date or timezone.localdate()
    days_ahead = weekday - 1 - start_date.weekday()
    if days_ahead < 0:
        days_ahead += 7
    return start_date + timedelta(days=days_ahead)


def _aware_datetime(date, clock_time):
    value = datetime.combine(date, clock_time)
    if timezone.is_naive(value):
        try:
            return timezone.make_aware(value, timezone.get_current_timezone())
        except Exception:
            return value
    return value


def generate_schedule_assignments(schedule, weeks=1):
    if not schedule.is_active or not schedule.auto_assignment or not schedule.lesson_id:
        return 0

    created_count = 0
    templates = list(schedule.assignment_templates.all())
    first_date = schedule.schedule_date or next_weekday_date(schedule.weekday)
    period_start = schedule.start_time or PERIOD_TIMES.get(schedule.period, (time(8, 0), time(8, 45)))[0]

    for duplicate in schedule.assignments.exclude(scheduled_for=first_date):
        if not AssignmentSubmission.objects.filter(assignment=duplicate).exists():
            duplicate.delete()

    for week in range(weeks):
        scheduled_for = first_date + timedelta(days=7 * week)
        available_at = _aware_datetime(scheduled_for, period_start)
        deadline = available_at + timedelta(days=max(schedule.deadline_days, 1))
        expected_template_ids = {
            template.id for template in templates
        }
        if not templates:
            expected_template_ids.add(None)
        for stale_assignment in schedule.assignments.filter(
            scheduled_for=scheduled_for,
        ):
            if stale_assignment.schedule_template_id not in expected_template_ids:
                if not AssignmentSubmission.objects.filter(
                    assignment=stale_assignment,
                ).exists():
                    stale_assignment.delete()

        for template in templates or [None]:
            if template:
                values = {
                    'title': template.title,
                    'description': template.description,
                    'assignment_type': template.assignment_type,
                    'score': template.score,
                    'level': template.level,
                }
            else:
                values = {
                    'title': schedule.assignment_title.strip() or (
                        f"{schedule.subject} — {schedule.class_name}"
                    ),
                    'description': schedule.assignment_description.strip() or (
                        f"{schedule.subject} darsi bo'yicha uyga vazifa"
                    ),
                    'assignment_type': 'text',
                    'score': 5,
                    'level': 'easy',
                }

            assignment = Assignment.objects.filter(
                schedule=schedule,
                scheduled_for=scheduled_for,
                schedule_template=template,
            ).first()
            if assignment:
                for field, value in values.items():
                    setattr(assignment, field, value)
                assignment.available_at = available_at
                assignment.deadline = deadline
                assignment.target_class_name = schedule.class_name
                assignment.save(update_fields=[
                    *values.keys(),
                    'available_at',
                    'deadline',
                    'target_class_name',
                ])
                continue

            Assignment.objects.create(
                lesson=schedule.lesson,
                **values,
                target_class_name=schedule.class_name,
                available_at=available_at,
                deadline=deadline,
                schedule=schedule,
                schedule_template=template,
                scheduled_for=scheduled_for,
            )
            created_count += 1

    return created_count
