from django import forms

from .models import (
    Quiz,
    Question,
    AnswerOption
)


class QuizForm(forms.ModelForm):

    def __init__(self, *args, lesson=None, **kwargs):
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

        if lesson is not None:
            self.fields["lesson"].initial = lesson

            self.fields["lesson"].disabled = True
            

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