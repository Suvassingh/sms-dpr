from datetime import datetime, timezone as dt_tz
from django.db import transaction
from django.db.models import Count, Q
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


def calculate_library_fine(due_date, ref_dt=None) -> tuple[int, float]:
    """Late fine rule: Rs. 3/day for first 5 late days, then Rs. 5/day from day 6 onward."""
    ref = ref_dt or timezone.now()
    due_d = timezone.localtime(due_date).date() if timezone.is_aware(due_date) else due_date.date()
    ref_d = timezone.localtime(ref).date() if timezone.is_aware(ref) else ref.date()
    days_late = max(0, (ref_d - due_d).days)
    if days_late <= 0:
        return 0, 0.0
    if days_late <= 5:
        return days_late, float(days_late * 3)
    return days_late, float(15 + (days_late - 5) * 5)


def _resolve_borrower_display(user) -> dict:
    if not user:
        return {
            "borrowerId": "",
            "borrowerCode": "",
            "borrowerName": "Unknown",
            "borrowerEmail": "",
            "borrowerPhone": "",
            "borrowerType": "Unknown",
            "borrowerDetails": "",
        }
    sp = getattr(user, "student_profile", None)
    tp = getattr(user, "teacher_profile", None)
    if sp:
        code = sp.student_id
        kind = "Student"
        details = f"Class {sp.class_name}-{sp.section}".strip("-")
    elif tp:
        code = tp.teacher_id
        kind = "Teacher"
        details = tp.designation or "Teacher"
    else:
        code = f"STF-{str(user.id)[:6].upper()}"
        kind = user.role.capitalize()
        details = user.role.capitalize()
    return {
        "borrowerId": str(user.id),
        "borrowerCode": code,
        "borrowerName": user.name,
        "borrowerEmail": user.email or "",
        "borrowerPhone": user.phone or "",
        "borrowerType": kind,
        "borrowerDetails": details,
    }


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
    borrower = _resolve_borrower_display(getattr(i, "issued_to", None))
    if i.status == "returned":
        days_late, _ = calculate_library_fine(i.due_date, i.return_date or i.due_date)
        calc_fine = float(i.fine or 0)
        display_status = "returned"
    else:
        days_late, calc_fine = calculate_library_fine(i.due_date)
        display_status = "overdue" if days_late > 0 else "issued"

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
        **borrower,
        "issueDate": i.issue_date.isoformat() if i.issue_date else None,
        "dueDate": i.due_date.isoformat(),
        "returnDate": i.return_date.isoformat() if i.return_date else None,
        "status": i.status,
        "displayStatus": display_status,
        "daysLate": days_late,
        "fine": float(i.fine or 0),
        "calculatedFine": calc_fine,
        "issuedBy": str(i.issued_by_id) if i.issued_by_id else None,
    }


class BookListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin", "teacher", "librarian")(), has_teacher_perm("canManageLibrary")()]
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
        title = (request.data.get("title") or "").strip()
        author = (request.data.get("author") or "").strip()
        if not title or not author:
            return fail("Title and author are required.", 400)
        total = int(request.data.get("totalCopies") or 1)
        if total < 1:
            return fail("Total copies must be at least 1.", 400)
        raw_avail = request.data.get("availableCopies")
        avail = int(raw_avail) if raw_avail is not None else total
        avail = max(0, min(total, avail))
        cat_name = (request.data.get("category") or "").strip()
        if cat_name:
            BookCategory.objects.get_or_create(school=request.school, name=cat_name)
        book = Book.objects.create(
            school=request.school,
            title=title,
            author=author,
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


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher", "librarian"), has_teacher_perm("canManageLibrary")])
def list_library_borrowers(request):
    from apps.accounts.models import User

    btype = (request.query_params.get("type") or "").strip().lower()
    search = (request.query_params.get("search") or "").strip().lower()
    qs = (
        User.objects.filter(
            school=request.school,
            is_active=True,
            role__in=["student", "teacher", "accountant", "receptionist", "librarian"],
        )
        .select_related("student_profile", "teacher_profile")
        .order_by("role", "name")
    )
    if btype == "student":
        qs = qs.filter(role="student")
    elif btype == "staff":
        qs = qs.filter(role__in=["teacher", "accountant", "receptionist", "librarian"])

    items = []
    for u in qs:
        row = _resolve_borrower_display(u)
        if search:
            hay = f"{row['borrowerName']} {row['borrowerCode']} {row['borrowerEmail']}".lower()
            if search not in hay:
                continue
        items.append(row)
    return ok(data=items[:150])


@api_view(["POST"])
@permission_classes([is_role("schooladmin", "teacher", "librarian"), has_teacher_perm("canManageLibrary")])
def issue_book(request):
    from apps.accounts.models import StudentProfile, TeacherProfile, User

    book_id = request.data.get("bookId")
    issued_to_raw = (request.data.get("issuedTo") or request.data.get("studentId") or "").strip()
    issued_to_model = request.data.get("issuedToModel")
    due_date = request.data.get("dueDate")

    if not issued_to_raw or not due_date:
        return fail("Borrower ID and Due Date are required.", 400)

    target_user = None
    sp = StudentProfile.objects.select_related("user").filter(student_id__iexact=issued_to_raw, school=request.school).first()
    if sp:
        target_user = sp.user
    if not target_user:
        tp = TeacherProfile.objects.select_related("user").filter(teacher_id__iexact=issued_to_raw, school=request.school).first()
        if tp:
            target_user = tp.user
    if not target_user and issued_to_raw.upper().startswith("STF-"):
        prefix = issued_to_raw[4:].lower()
        for u in User.objects.filter(school=request.school, role__in=["accountant", "receptionist", "librarian", "teacher"]):
            if str(u.id).lower().startswith(prefix):
                target_user = u
                break
    if not target_user:
        try:
            target_user = User.objects.filter(id=issued_to_raw, school=request.school).first()
        except Exception:
            target_user = None
    if not target_user:
        target_user = User.objects.filter(email__iexact=issued_to_raw, school=request.school).first()
    if not target_user:
        return fail("Borrower not found. Enter a valid Student ID (STU-...), Teacher ID (TCH-...), or email.", 400)

    if not issued_to_model:
        issued_to_model = "Student" if target_user.role == "student" else "Staff"

    with transaction.atomic():
        book = Book.objects.select_for_update().filter(id=book_id, school=request.school).first()
        if not book or book.available_copies < 1:
            return fail("Book not available.", 400)
        if BookIssue.objects.filter(book=book, school=request.school, issued_to=target_user, status="issued").exists():
            return fail("This borrower already has an unreturned copy of this book.", 400)
        book.available_copies = max(0, book.available_copies - 1)
        book.save(update_fields=["available_copies"])
        issue = BookIssue.objects.create(
            school=request.school,
            book=book,
            issued_to=target_user,
            issued_to_model=issued_to_model,
            due_date=_parse_dt(due_date),
            issued_by=request.user,
        )
    log_audit(
        request,
        "library.book_issued",
        "BookIssue",
        str(issue.id),
        {"book": book.title, "borrower": target_user.name},
    )
    issue = BookIssue.objects.select_related("book", "issued_to__student_profile", "issued_to__teacher_profile").get(pk=issue.pk)
    return ok(data=_serialize_issue(issue), message="Book issued.", status_code=201)


@api_view(["PUT", "POST"])
@permission_classes([is_role("schooladmin", "teacher", "librarian"), has_teacher_perm("canManageLibrary")])
def return_book(request, pk):
    with transaction.atomic():
        issue = (
            BookIssue.objects.select_for_update()
            .filter(id=pk, school=request.school)
            .first()
        )
        if not issue:
            return fail("Issue record not found.", 404)
        if issue.status == "returned":
            return fail("This book has already been returned.", 400)

        book = Book.objects.select_for_update().get(pk=issue.book_id)
        now = timezone.now()
        days_late, fine = calculate_library_fine(issue.due_date, now)
        issue.return_date = now
        issue.status = "returned"
        issue.fine = fine
        issue.save(update_fields=["return_date", "status", "fine"])

        # Restore available copies while strictly capping at book.total_copies
        remaining_active = BookIssue.objects.filter(book=book, school=request.school, status="issued").count()
        book.available_copies = min(book.total_copies, max(0, book.total_copies - remaining_active))
        book.save(update_fields=["available_copies"])

    log_audit(
        request,
        "library.book_returned",
        "BookIssue",
        str(issue.id),
        {"book": book.title, "daysLate": days_late, "fine": fine},
    )
    issue = BookIssue.objects.select_related("book", "issued_to__student_profile", "issued_to__teacher_profile").get(pk=issue.pk)
    return ok(
        data=_serialize_issue(issue),
        message="Book returned.",
        daysLate=days_late,
        fineAmount=fine,
        fine=f"Fine: Rs.{fine:.0f}" if fine > 0 else "No fine.",
    )


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher", "librarian", "student")])
def get_issued_books(request):
    qs = BookIssue.objects.filter(school=request.school)
    if request.user.role == "student":
        qs = qs.filter(issued_to=request.user)
    issues = list(
        qs.select_related("book", "issued_to__student_profile", "issued_to__teacher_profile").order_by("-issue_date")
    )
    serialized = [_serialize_issue(i) for i in issues]

    active_count = sum(1 for x in serialized if x["status"] != "returned")
    overdue_count = sum(1 for x in serialized if x["displayStatus"] == "overdue")
    returned_count = sum(1 for x in serialized if x["status"] == "returned")
    total_fine_collected = sum(x["fine"] for x in serialized if x["status"] == "returned")
    total_accrued_fine = sum(x["calculatedFine"] for x in serialized if x["displayStatus"] == "overdue")

    status_filter = (request.query_params.get("status") or "all").strip().lower()
    search = (request.query_params.get("search") or "").strip().lower()
    filtered = serialized
    if status_filter == "active":
        filtered = [x for x in filtered if x["status"] != "returned"]
    elif status_filter == "overdue":
        filtered = [x for x in filtered if x["displayStatus"] == "overdue"]
    elif status_filter == "returned":
        filtered = [x for x in filtered if x["status"] == "returned"]
    if search:
        filtered = [
            x
            for x in filtered
            if search in (x["book"]["title"] or "").lower()
            or search in (x["borrowerName"] or "").lower()
            or search in (x["borrowerCode"] or "").lower()
        ]

    return ok(
        data=filtered,
        overdueCount=overdue_count,
        summary={
            "activeCount": active_count,
            "overdueCount": overdue_count,
            "returnedCount": returned_count,
            "totalFineCollected": total_fine_collected,
            "totalAccruedFine": total_accrued_fine,
            "finePolicy": "Rs. 3/day for first 5 late days, then Rs. 5/day onward",
        },
    )


@api_view(["POST"])
@permission_classes([is_role("schooladmin", "teacher", "librarian"), has_teacher_perm("canManageLibrary")])
def remind_overdue_books(request):
    from apps.communication.views_notifications import _send_email_via_provider, _send_sms_via_provider, dispatch_notification

    issue_id = request.data.get("issueId")
    qs = BookIssue.objects.filter(school=request.school, status="issued").select_related("book", "issued_to")
    if issue_id:
        qs = qs.filter(id=issue_id)

    notified = 0
    for issue in qs:
        days_late, fine = calculate_library_fine(issue.due_date)
        if days_late <= 0 and not issue_id:
            continue
        user = issue.issued_to
        title = f"Library Return Reminder: {issue.book.title}"
        body = (
            f"Book '{issue.book.title}' is overdue by {days_late} day(s). Current fine: Rs. {fine:.0f}. Please return it promptly."
            if days_late > 0
            else f"Reminder: Book '{issue.book.title}' is due on {issue.due_date.date().isoformat()}."
        )
        dispatch_notification(request.school, user, title, body, category="library", channel="in_app", link="/library")
        if user.email:
            _send_email_via_provider(request.school, user.email, title, body, explicit=True, actor=request.user)
        if user.phone:
            _send_sms_via_provider(request.school, user.phone, body, explicit=True, actor=request.user)
        notified += 1

    return ok(data={"notified": notified}, message=f"Sent library reminder to {notified} borrower(s).")


class BookDetailView(APIView):
    permission_classes = [is_role("schooladmin", "teacher", "librarian"), has_teacher_perm("canManageLibrary")]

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
        if "publishYear" in request.data:
            book.publish_year = request.data["publishYear"] or None

        active_issues = BookIssue.objects.filter(book=book, school=request.school, status="issued").count()
        if "totalCopies" in request.data and request.data["totalCopies"] is not None:
            new_total = int(request.data["totalCopies"])
            if new_total < 1:
                return fail("Total copies must be at least 1.", 400)
            if new_total < active_issues:
                return fail(f"Cannot set total copies ({new_total}) below currently issued copies ({active_issues}).", 400)
            book.total_copies = new_total

        max_avail = max(0, book.total_copies - active_issues)
        if "availableCopies" in request.data and request.data["availableCopies"] is not None:
            book.available_copies = max(0, min(max_avail, int(request.data["availableCopies"])))
        else:
            book.available_copies = max_avail

        book.category = (book.category or "").strip()
        if book.category:
            BookCategory.objects.get_or_create(school=request.school, name=book.category)
        book.save()
        log_audit(request, "library.book_updated", "Book", str(book.id), {"title": book.title})
        return ok(data=_serialize_book(book), message="Book updated.")

    def delete(self, request, pk):
        book = Book.objects.filter(id=pk, school=request.school).first()
        if not book:
            return fail("Book not found.", 404)
        if BookIssue.objects.filter(book=book, school=request.school, status="issued").exists():
            return fail("Cannot delete book while copies are currently issued.", 400)
        title = book.title
        book.delete()
        log_audit(request, "library.book_deleted", "Book", str(pk), {"title": title})
        return ok(message="Book deleted.")


class BookCategoryListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin", "teacher", "librarian")(), has_teacher_perm("canManageLibrary")()]
        return [IsAuthenticated()]

    def get(self, request):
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

        counts_map = dict(
            Book.objects.filter(school=request.school)
            .exclude(category="")
            .values("category")
            .annotate(cnt=Count("id"))
            .values_list("category", "cnt")
        )
        cats = BookCategory.objects.filter(school=request.school).order_by("name")
        return ok(
            data=[
                {
                    "_id": str(c.id),
                    "id": str(c.id),
                    "name": c.name,
                    "description": c.description,
                    "bookCount": counts_map.get(c.name, 0),
                }
                for c in cats
            ]
        )

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        if not name:
            return fail("Category name required.", 400)
        c, created = BookCategory.objects.get_or_create(
            school=request.school, name=name, defaults={"description": request.data.get("description") or ""}
        )
        if not created and "description" in request.data:
            c.description = request.data.get("description") or ""
            c.save(update_fields=["description"])
        return ok(
            data={"_id": str(c.id), "id": str(c.id), "name": c.name, "description": c.description, "bookCount": 0},
            status_code=201,
        )


class BookCategoryDetailView(APIView):
    permission_classes = [is_role("schooladmin", "teacher", "librarian"), has_teacher_perm("canManageLibrary")]

    def put(self, request, pk):
        cat = BookCategory.objects.filter(id=pk, school=request.school).first()
        if not cat:
            return fail("Category not found.", 404)
        old_name = cat.name
        new_name = (request.data.get("name") or "").strip() if "name" in request.data else old_name
        if not new_name:
            return fail("Category name cannot be empty.", 400)
        if new_name != old_name and BookCategory.objects.filter(school=request.school, name=new_name).exclude(id=cat.id).exists():
            return fail("Another category with this name already exists.", 400)
        cat.name = new_name
        if "description" in request.data and request.data["description"] is not None:
            cat.description = str(request.data["description"]).strip()
        cat.save()
        if new_name != old_name:
            Book.objects.filter(school=request.school, category=old_name).update(category=new_name)
        log_audit(request, "library.category_updated", "BookCategory", str(cat.id), {"old": old_name, "new": new_name})
        return ok(data={"_id": str(cat.id), "id": str(cat.id), "name": cat.name, "description": cat.description}, message="Category updated.")

    def delete(self, request, pk):
        cat = BookCategory.objects.filter(id=pk, school=request.school).first()
        if not cat:
            return fail("Category not found.", 404)
        cat_name = cat.name
        Book.objects.filter(school=request.school, category=cat_name).update(category="")
        cat.delete()
        log_audit(request, "library.category_deleted", "BookCategory", str(pk), {"name": cat_name})
        return ok(message="Category deleted.")
