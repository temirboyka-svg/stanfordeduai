from django import forms

from main.models import Course, Lesson

from .models import (
    Quiz,
    Question,
    AnswerOption
)


class LessonCourseSelect(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(
            name,
            value,
            label,
            selected,
            index,
            subindex=subindex,
            attrs=attrs,
        )
        lesson = getattr(value, "instance", None)
        if lesson is not None:
            option["attrs"]["data-course-id"] = str(lesson.course_id)
        return option


class QuizForm(forms.ModelForm):
    course = forms.ModelChoiceField(
        queryset=Course.objects.none(),
        label="Kurs",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(
        self,
        *args,
        lesson=None,
        user=None,
        select_location=False,
        **kwargs
    ):
        super().__init__(*args, **kwargs)

        self.fields["lesson"].widget.attrs.update({
            "class": "form-select"
        })

        self.fields["is_active"].widget.attrs.update({
            "class": "form-check-input"
        })

        self.fields["random_questions"].widget.attrs.update({
            "class": "form-check-input"
        })

        self.fields["show_result"].widget.attrs.update({
            "class": "form-check-input"
        })

        self.fields["show_correct_answers"].widget.attrs.update({
            "class": "form-check-input"
        })

        if select_location:
            if user is not None and user.is_superuser:
                courses = Course.objects.all().order_by("title")
            elif user is not None:
                courses = Course.objects.filter(teacher=user).order_by("title")
            else:
                courses = Course.objects.none()

            self.fields["course"].queryset = courses
            self.fields["lesson"].queryset = Lesson.objects.filter(
                course__in=courses
            ).select_related("course").order_by("course__title", "order", "title")
            self.fields["lesson"].widget = LessonCourseSelect(
                attrs={"class": "form-select"}
            )
            self.fields["lesson"].label = "Dars / mavzu"
            if lesson is not None:
                self.initial.setdefault("course", lesson.course_id)
                self.initial.setdefault("lesson", lesson.id)
        else:
            self.fields.pop("course")

        if lesson is not None and not select_location:
            self.fields["lesson"].initial = lesson

            self.fields["lesson"].disabled = True

    def clean(self):
        cleaned_data = super().clean()
        course = cleaned_data.get("course")
        lesson = cleaned_data.get("lesson")
        if course and lesson and lesson.course_id != course.id:
            self.add_error(
                "lesson",
                "Tanlangan dars ko'rsatilgan kursga tegishli emas.",
            )
        return cleaned_data


    class Meta:

        model = Quiz

        fields = [
            "lesson",
            "title",
            "description",
            "is_active",
            "random_questions",
            "show_result",
            "show_correct_answers",
            "passing_score",
            "time_limit",
        ]

        widgets = {

            "title": forms.TextInput(

                attrs={

                    "class": "form-control"

                }

            ),

            "description": forms.Textarea(

                attrs={

                    "class": "form-control",

                    "rows": 4

                }

            ),

            "passing_score": forms.NumberInput(

                attrs={

                    "class": "form-control"

                }

            ),

            "time_limit": forms.NumberInput(

                attrs={

                    "class": "form-control"

                }

            ),

        }


class QuestionForm(forms.ModelForm):

    class Meta:

        model = Question

        fields = [
            "title",
            "image",
            "code",
            "explanation",
            "question_type",
            "difficulty",
            "points",
            "expected_answer",
            "expected_code",
            "time_limit",
            "is_required",
            "is_active",
        ]

        widgets = {

            "title": forms.Textarea(

                attrs={

                    "class": "form-control",

                    "rows": 5

                }

            ),

            "code": forms.Textarea(

                attrs={

                    "class": "form-control font-monospace",

                    "rows": 8

                }

            ),

            "explanation": forms.Textarea(

                attrs={

                    "class": "form-control",

                    "rows": 5

                }

            ),

            "difficulty": forms.Select(

                attrs={

                    "class": "form-select"

                }

            ),

            "question_type": forms.Select(

                attrs={

                    "class": "form-select"

                }

            ),

            "points": forms.NumberInput(

                attrs={

                    "class": "form-control"

                }

            ),

            "time_limit": forms.NumberInput(

                attrs={

                    "class": "form-control"

                }

            ),

        }


class AnswerOptionForm(forms.ModelForm):

    class Meta:

        model = AnswerOption

        fields = [
            "text",
            "image",
            "is_correct",
        ]

        widgets = {

            "text": forms.Textarea(

                attrs={

                    "class": "form-control",

                    "rows": 2

                }

            ),

        }