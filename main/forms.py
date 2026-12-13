from django import forms

from main.models import Course, EBook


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