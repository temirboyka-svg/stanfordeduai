from django import forms

from main.models import Course, EBook, Lesson
from main.services.lesson_guide import get_lesson_guide_materials


class TeacherCourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ('title', 'description')
        labels = {
            'title': 'Kurs nomi',
            'description': 'Kurs tavsifi',
        }
        widgets = {
            'title': forms.TextInput(attrs={'class': 'lesson-edit-input'}),
            'description': forms.Textarea(
                attrs={'class': 'lesson-edit-textarea', 'rows': 8}
            ),
        }


class TeacherLessonForm(forms.ModelForm):
    content = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={'class': 'lesson-edit-textarea', 'rows': 12}
        ),
    )

    class Meta:
        model = Lesson
        fields = (
            'title',
            'lesson_type',
            'video_url',
            'pdf_file',
            'qr_image',
            'order',
            'content',
        )
        labels = {
            'title': 'Dars nomi',
            'lesson_type': 'Darslik turi',
            'video_url': 'Video havolasi',
            'pdf_file': 'PDF fayl',
            'qr_image': 'QR Code URL',
            'order': 'Dars tartibi',
            'content': 'Dars matni',
        }
        help_texts = {
            'video_url': 'YouTube video havolasini kiriting.',
            'pdf_file': 'Faqat PDF, hajmi 40 MB gacha.',
        }
        widgets = {
            'title': forms.TextInput(attrs={'class': 'lesson-edit-input'}),
            'lesson_type': forms.Select(attrs={'class': 'lesson-edit-input'}),
            'video_url': forms.URLInput(
                attrs={
                    'class': 'lesson-edit-input',
                    'placeholder': 'https://www.youtube.com/watch?v=...',
                }
            ),
            'pdf_file': forms.ClearableFileInput(
                attrs={'class': 'lesson-edit-input', 'accept': '.pdf,application/pdf'}
            ),
            'qr_image': forms.URLInput(
                attrs={'class': 'lesson-edit-input', 'placeholder': 'QR rasm havolasi'}
            ),
            'order': forms.NumberInput(
                attrs={'class': 'lesson-edit-input', 'min': 1}
            ),
        }

    def clean_pdf_file(self):
        uploaded_file = self.cleaned_data.get('pdf_file')
        if not uploaded_file or getattr(uploaded_file, '_committed', False):
            return uploaded_file

        if not uploaded_file.name.lower().endswith('.pdf'):
            raise forms.ValidationError('Faqat PDF formatidagi fayl yuklang.')

        if uploaded_file.size > 40 * 1024 * 1024:
            raise forms.ValidationError('PDF hajmi 40 MB dan oshmasligi kerak.')

        header = uploaded_file.read(5)
        uploaded_file.seek(0)
        if header != b'%PDF-':
            raise forms.ValidationError('Yuklangan fayl haqiqiy PDF emas.')

        return uploaded_file

    def clean(self):
        cleaned_data = super().clean()
        lesson_type = cleaned_data.get('lesson_type')

        if lesson_type == 'video' and not cleaned_data.get('video_url'):
            self.add_error('video_url', 'Video havolasini kiriting.')
        elif lesson_type == 'pdf':
            pdf_file = cleaned_data.get('pdf_file')
            has_existing_guide = (
                self.instance.pk
                and get_lesson_guide_materials(self.instance).exists()
            )
            if not pdf_file and not has_existing_guide and (
                pdf_file is False or not self.instance.pdf_file
            ):
                self.add_error('pdf_file', 'PDF faylni yuklang.')

        return cleaned_data


class EBookForm(forms.ModelForm):
    class Meta:
        model = EBook
        fields = (
            'title',
            'author',
            'description',
            'file',
            'cover',
            'is_published',
        )
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'author': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 5}
            ),
            'file': forms.ClearableFileInput(
                attrs={'class': 'form-control', 'accept': '.pdf,application/pdf'}
            ),
            'cover': forms.ClearableFileInput(
                attrs={'class': 'form-control', 'accept': 'image/*'}
            ),
        }

    def clean_file(self):
        uploaded_file = self.cleaned_data.get('file')
        if not uploaded_file or getattr(uploaded_file, '_committed', False):
            return uploaded_file

        if not uploaded_file.name.lower().endswith('.pdf'):
            raise forms.ValidationError('Faqat PDF formatidagi kitob yuklang.')

        if uploaded_file.size > 40 * 1024 * 1024:
            raise forms.ValidationError('PDF hajmi 40 MB dan oshmasligi kerak.')

        header = uploaded_file.read(5)
        uploaded_file.seek(0)
        if header != b'%PDF-':
            raise forms.ValidationError('Yuklangan fayl haqiqiy PDF emas.')

        return uploaded_file