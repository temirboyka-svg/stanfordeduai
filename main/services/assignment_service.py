from main.models import AssignmentSubmission


class AssignmentService:

    @staticmethod
    def submit_assignment(
        assignment,
        student,
        message,
        attachment=None,
    ):

        submission = AssignmentSubmission.objects.create(
            assignment=assignment,
            student=student,
            message=message,
            attachment=attachment,
        )

        return submission