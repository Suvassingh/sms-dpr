from datetime import datetime, timezone as dt_tz
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from apps.library.models import Book, BookCategory, BookIssue
from core.audit import log_audit
from core.permissions import has_teacher_perm, is_role
from core.responses import fail, ok


def _parse_dt(val) -> datetime:
    if isinstance(val, datetime):
        return val
    s = str(val).strip()
    if len(s) == 10:
        return datetime.fromisoformat(s + "T23:59:59+00:00")
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=dt_tz.utc)
    return dt


def _serialize_book(b: Book) -> dict:
    return {
        "_id": str(b.id),
        "id": str(b.id),
        "school": str(b.school_id),
        "title": b.title,
        "author": b.author,
        "isbn": b.isbn,
        "category": b.category,
        "publisher": b.publisher,
        "totalCopies": b.total_copies,
        "availableCopies": b.available_copies,
        "shelfNumber": b.shelf_number,
        "publishYear": b.publish_year,
        "createdAt": b.created_at.isoformat() if b.created_at else None,
    }


def _serialize_issue(i: BookIssue) -> dict:
    return {
        "_id": str(i.id),
        "id": str(i.id),
        "school": str(i.school_id),
        "book": {
            "_id": str(i.book.id),
            "title": i.book.title,
            "author": i.book.author,
            "isbn": i.book.isbn,
        },
        "issuedTo": str(i.issued_to_id),
        "issuedToModel": i.issued_to_model,
        "issueDate": i.issue_date.isoformat() if i.issue_date else None,
        "dueDate": i.due_date.isoformat(),
        "returnDate": i.return_date.isoformat() if i.return_date else None,
        "status": i.status,
        "fine": i.fine,
        "issuedBy": str(i.issued_by_id) if i.issued_by_id else None,
    }


class BookListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin", "teacher")(), has_teacher_perm("canManageLibrary")()]
        return [IsAuthenticated()]

    def get(self, request):
        qs = Book.objects.filter(school=request.school).order_by("title")
        if request.query_params.get("category"):
            qs = qs.filter(category=request.query_params["category"])
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(author__icontains=search) | Q(isbn__icontains=search))
        return ok(data=[_serialize_book(b) for b in qs])

    def post(self, request):
        total = int(request.data.get("totalCopies") or 1)
        avail = int(request.data.get("availableCopies") if request.data.get("availableCopies") is not None else total)
        cat_name = (request.data.get("category") or "").strip()
        if cat_name:
            BookCategory.objects.get_or_create(school=request.school, name=cat_name)
        book = Book.objects.create(
            school=request.school,
            title=(request.data.get("title") or "").strip(),
            author=(request.data.get("author") or "").strip(),
            isbn=(request.data.get("isbn") or "").strip(),
            category=cat_name,
            publisher=(request.data.get("publisher") or "").strip(),
            total_copies=total,
            available_copies=avail,
            shelf_number=(request.data.get("shelfNumber") or "").strip(),
            publish_year=request.data.get("publishYear") or None,
        )
        log_audit(request, "library.book_created", "Book", str(book.id), {"title": book.title, "category": cat_name})
        return ok(data=_serialize_book(book), message="Book added.", status_code=201)


@api_view(["POST"])
@permission_classes([is_role("schooladmin", "teacher"), has_teacher_perm("canManageLibrary")])
def issue_book(request):
    from apps.accounts.models import StudentProfile, TeacherProfile, User

    book_id = request.data.get("bookId")
    issued_to_raw = (request.data.get("issuedTo") or "").strip()
    issued_to_model = request.data.get("issuedToModel") or "Student"
    due_date = request.data.get("dueDate")

    if not issued_to_raw:
        return fail("Borrower ID is required.", 400)

    target_user = None
    # 1. Try StudentProfile.student_id (e.g. STU-2026-0001)
    sp = StudentProfile.objects.select_related("user").filter(student_id__iexact=issued_to_raw, school=request.school).first()
    if sp:
        target_user = sp.user
    # 2. Try TeacherProfile.teacher_id (e.g. TCH-2026-0001)
    if not target_user:
        tp = TeacherProfile.objects.select_related("user").filter(teacher_id__iexact=issued_to_raw, school=request.school).first()
        if tp:
            target_user = tp.user
    # 3. Try User.id (UUID) or email
    if not target_user:
        try:
            target_user = User.objects.filter(id=issued_to_raw, school=request.school).first()
        except Exception:
            target_user = None
    if not target_user:
        target_user = User.objects.filter(email__iexact=issued_to_raw, school=request.school).first()
    if not target_user:
        return fail("Borrower not found. Enter a valid Student ID, Teacher ID, or email.", 400)

    with transaction.atomic():
        book = Book.objects.select_for_update().filter(id=book_id, school=request.school).first()
        if not book or book.available_copies < 1:
            return fail("Book not available.", 400)
        book.available_copies -= 1
        book.save(update_fields=["available_copies"])
        issue = BookIssue.objects.create(
            school=request.school,
            book=book,
            issued_to=target_user,
            issued_to_model=issued_to_model,
            due_date=_parse_dt(due_date),
            issued_by=request.user,
        )
    log_audit(request, "library.book_issued", "BookIssue", str(issue.id), {"book": book.title})
    return ok(data=_serialize_issue(issue), message="Book issued.", status_code=201)


@api_view(["PUT", "POST"])
@permission_classes([is_role("schooladmin", "teacher"), has_teacher_perm("canManageLibrary")])
def return_book(request, pk):
    with transaction.atomic():
        issue = BookIssue.objects.select_related("book").filter(id=pk, school=request.school).first()
        if not issue:
            return fail("Issue record not found.", 404)
        now = timezone.now()
        days_late = max(0, (now - issue.due_date).days)
        fine = days_late * 2
        issue.return_date = now
        issue.status = "returned"
        issue.fine = fine
        issue.save(update_fields=["return_date", "status", "fine"])
        Book.objects.filter(pk=issue.book_id).update(available_copies=F("available_copies") + 1)
    return ok(message="Book returned.", fine=f"Fine: Rs.{fine}" if fine > 0 else "No fine.")


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher", "student")])
def get_issued_books(request):
    qs = BookIssue.objects.filter(school=request.school, status="issued")
    if request.user.role == "student":
        qs = qs.filter(issued_to=request.user)
    issues = list(qs.select_related("book").order_by("due_date"))
    now = timezone.now()
    overdue_count = sum(1 for i in issues if i.due_date < now)
    return ok(data=[_serialize_issue(i) for i in issues], overdueCount=overdue_count)


class BookDetailView(APIView):
    permission_classes = [is_role("schooladmin", "teacher"), has_teacher_perm("canManageLibrary")]

    def put(self, request, pk):
        book = Book.objects.filter(id=pk, school=request.school).first()
        if not book:
            return fail("Book not found.", 404)
        for body_key, field in [
            ("title", "title"),
            ("author", "author"),
            ("isbn", "isbn"),
            ("category", "category"),
            ("publisher", "publisher"),
            ("shelfNumber", "shelf_number"),
        ]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(book, field, request.data[body_key])
        if "totalCopies" in request.data and request.data["totalCopies"] is not None:
            book.total_copies = int(request.data["totalCopies"])
        if "availableCopies" in request.data and request.data["availableCopies"] is not None:
            book.available_copies = int(request.data["availableCopies"])
        book.category = (book.category or "").strip()
        if book.category:
            BookCategory.objects.get_or_create(school=request.school, name=book.category)
        book.save()
        return ok(data=_serialize_book(book), message="Book updated.")

    def delete(self, request, pk):
        book = Book.objects.filter(id=pk, school=request.school).first()
        if not book:
            return fail("Book not found.", 404)
        book.delete()
        return ok(message="Book deleted.")


class BookCategoryListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin", "teacher")(), has_teacher_perm("canManageLibrary")()]
        return [IsAuthenticated()]

    def get(self, request):
        # Ensure any category string already used on books is also present in BookCategory
        existing_names = set(BookCategory.objects.filter(school=request.school).values_list("name", flat=True))
        book_cats = (
            Book.objects.filter(school=request.school)
            .exclude(category="")
            .values_list("category", flat=True)
            .distinct()
        )
        for bc in book_cats:
            cleaned = (bc or "").strip()
            if cleaned and cleaned not in existing_names:
                BookCategory.objects.get_or_create(school=request.school, name=cleaned)
                existing_names.add(cleaned)

        cats = BookCategory.objects.filter(school=request.school).order_by("name")
        return ok(data=[{"_id": str(c.id), "id": str(c.id), "name": c.name, "description": c.description} for c in cats])

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        if not name:
            return fail("Category name required.", 400)
        c, _ = BookCategory.objects.get_or_create(
            school=request.school, name=name, defaults={"description": request.data.get("description") or ""}
        )
        return ok(data={"_id": str(c.id), "name": c.name, "description": c.description}, status_code=201)
