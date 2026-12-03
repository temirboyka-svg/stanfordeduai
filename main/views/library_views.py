from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from main.forms import EBookForm
from main.models import EBook
from main.permissions import superuser_required, teacher_or_superuser_required


def library(request):
    books = EBook.objects.filter(is_published=True).order_by('-created_at')
    return render(request, 'library/library.html', {'books': books})


def ebook_detail(request, book_id):
    book = get_object_or_404(EBook, id=book_id, is_published=True)
    return render(request, 'library/book_detail.html', {'book': book})


def _managed_books(user):
    books = EBook.objects.select_related('created_by')
    if not user.is_superuser:
        books = books.filter(created_by=user)
    return books.order_by('-created_at')


def _managed_book(user, book_id):
    return get_object_or_404(_managed_books(user), id=book_id)


def _book_list(request, base_template, add_url, edit_url, delete_url):
    return render(
        request,
        'library/manage_books.html',
        {
            'base_template': base_template,
            'books': _managed_books(request.user),
            'add_url': add_url,
            'edit_url': edit_url,
            'delete_url': delete_url,
        },
    )


def _book_form(request, base_template, list_url, book=None):
    original_file_name = (
        book.file.name
        if book and book.file
        else None
    )
    original_cover_name = (
        book.cover.name
        if book and book.cover
        else None
    )
    form = EBookForm(
        request.POST or None,
        request.FILES or None,
        instance=book,
    )

    if request.method == 'POST' and form.is_valid():
        saved_book = form.save(commit=False)
        if saved_book.pk is None:
            saved_book.created_by = request.user
        saved_book.save()

        if (
            original_file_name
            and saved_book.file.name != original_file_name
        ):
            saved_book.file.storage.delete(original_file_name)
        if (
            original_cover_name
            and (
                not saved_book.cover
                or saved_book.cover.name != original_cover_name
            )
        ):
            book.cover.storage.delete(original_cover_name)

        messages.success(
            request,
            'Elektron kitob muvaffaqiyatli saqlandi.',
        )
        return redirect(list_url)

    return render(
        request,
        'library/book_form.html',
        {
            'base_template': base_template,
            'form': form,
            'book': book,
            'list_url': list_url,
        },
    )


def _delete_book(request, book, list_url):
    if book.file:
        book.file.delete(save=False)
    if book.cover:
        book.cover.delete(save=False)
    book.delete()
    messages.success(request, 'Elektron kitob o‘chirildi.')
    return redirect(list_url)


@superuser_required
def admin_ebooks(request):
    return _book_list(
        request,
        'admin_panel/dashboard.html',
        'admin_ebook_add',
        'admin_ebook_edit',
        'admin_ebook_delete',
    )


@superuser_required
def admin_ebook_add(request):
    return _book_form(
        request,
        'admin_panel/dashboard.html',
        'admin_ebooks',
    )


@superuser_required
def admin_ebook_edit(request, book_id):
    book = get_object_or_404(EBook, id=book_id)
    return _book_form(
        request,
        'admin_panel/dashboard.html',
        'admin_ebooks',
        book,
    )


@superuser_required
@require_POST
def admin_ebook_delete(request, book_id):
    return _delete_book(
        request,
        get_object_or_404(EBook, id=book_id),
        'admin_ebooks',
    )


@teacher_or_superuser_required
def teacher_ebooks(request):
    return _book_list(
        request,
        'teacher_panel/teacher_base.html',
        'teacher_ebook_add',
        'teacher_ebook_edit',
        'teacher_ebook_delete',
    )


@teacher_or_superuser_required
def teacher_ebook_add(request):
    return _book_form(
        request,
        'teacher_panel/teacher_base.html',
        'teacher_ebooks',
    )


@teacher_or_superuser_required
def teacher_ebook_edit(request, book_id):
    book = _managed_book(request.user, book_id)
    return _book_form(
        request,
        'teacher_panel/teacher_base.html',
        'teacher_ebooks',
        book,
    )


@teacher_or_superuser_required
@require_POST
def teacher_ebook_delete(request, book_id):
    return _delete_book(
        request,
        _managed_book(request.user, book_id),
        'teacher_ebooks',
    )
