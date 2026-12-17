from django.db import models
from core.models import SchoolScopedModel


class Book(SchoolScopedModel):
    title = models.CharField(max_length=255)
    author = models.CharField(max_length=255)
    isbn = models.CharField(max_length=64, blank=True, default="")
    category = models.CharField(max_length=100, blank=True, default="")
    publisher = models.CharField(max_length=255, blank=True, default="")
    total_copies = models.IntegerField(default=1)
    available_copies = models.IntegerField(default=1)
    shelf_number = models.CharField(max_length=50, blank=True, default="")
    publish_year = models.IntegerField(null=True, blank=True)


class BookIssue(SchoolScopedModel):
    STATUS_CHOICES = [
        ("issued", "issued"),
        ("returned", "returned"),
        ("overdue", "overdue"),
    ]
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="issues")
    issued_to = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="borrowed_books"
    )
    issued_to_model = models.CharField(max_length=20, default="Student")
    issue_date = models.DateTimeField(auto_now_add=True)
    due_date = models.DateTimeField()
    return_date = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="issued")
    fine = models.FloatField(default=0)
    issued_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="issued_books"
    )


class BookCategory(SchoolScopedModel):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, default="")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school", "name"], name="uniq_school_book_category")]
