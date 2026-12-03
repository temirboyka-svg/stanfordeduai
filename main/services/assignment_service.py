from main.models import AssignmentSubmission


def adjusted_assignment_score(score, attempt_number):
    multiplier = {
        2: 0.8,
        3: 0.6,
    }.get(attempt_number, 1)
    return int(score * multiplier + 0.5)


class AssignmentService:

    @staticmethod
    def submit_assignment(
        assignment,
        student,
        message,
        attachment=None,
        attempt_number=1,
    ):

        submission = AssignmentSubmission.objects.create(
            assignment=assignment,
            student=student,
            message=message,
            attachment=attachment,
            attempt_number=attempt_number,
        )

        return submission