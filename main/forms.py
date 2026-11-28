from django import forms

from .models import Test


class TestForm(forms.ModelForm):

    class Meta:

        model = Test

        fields = "__all__"

        widgets = {

            "question": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 6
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

        }