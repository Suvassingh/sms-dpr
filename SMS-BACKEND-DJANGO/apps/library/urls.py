from django.urls import re_path
from apps.library import views

urlpatterns = [
    re_path(r"^library/books/(?P<pk>[^/]+)/?$", views.BookDetailView.as_view(), name="library-book-detail"),
    re_path(r"^library/books/?$", views.BookListCreateView.as_view(), name="library-books"),
    re_path(r"^library/categories/(?P<pk>[^/]+)/?$", views.BookCategoryDetailView.as_view(), name="library-category-detail"),
    re_path(r"^library/categories/?$", views.BookCategoryListCreateView.as_view(), name="library-categories"),
    re_path(r"^library/borrowers/?$", views.list_library_borrowers, name="library-borrowers"),
    re_path(r"^library/issue/?$", views.issue_book, name="library-issue"),
    re_path(r"^library/return/(?P<pk>[^/]+)/?$", views.return_book, name="library-return"),
    re_path(r"^library/issued/?$", views.get_issued_books, name="library-issued"),
    re_path(r"^library/remind-overdue/?$", views.remind_overdue_books, name="library-remind-overdue"),
]
