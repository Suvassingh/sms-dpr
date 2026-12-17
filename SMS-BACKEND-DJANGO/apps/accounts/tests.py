import pytest
from rest_framework.test import APIClient
from apps.accounts.models import School, StudentProfile, TeacherProfile, User


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def two_schools(db):
    from core.sequences import generate_school_code

    s1 = School.objects.create(school_name="Alpha School", school_code=generate_school_code(), is_verified=True)
    a1 = User.objects.create_user(
        id=s1.id, email="admin@alpha.edu", password="password123", name="Admin A", role="schooladmin", school=s1, is_verified=True
    )
    s2 = School.objects.create(school_name="Beta School", school_code=generate_school_code(), is_verified=True)
    a2 = User.objects.create_user(
        id=s2.id, email="admin@beta.edu", password="password123", name="Admin B", role="schooladmin", school=s2, is_verified=True
    )
    return (s1, a1), (s2, a2)


def _auth_client(client, email, password, role_path="admin"):
    res = client.post(f"/api/auth/{role_path}/login", {"email": email, "password": password}, format="json")
    assert res.status_code == 200, res.json()
    token = res.json()["token"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return res.json()


@pytest.mark.django_db
def test_health_and_404(client):
    res = client.get("/")
    assert res.status_code == 200
    assert res.json() == {"success": True, "message": "School Management API Running"}

    res_404 = client.get("/api/does-not-exist")
    assert res_404.status_code == 404
    assert res_404.json() == {"success": False, "message": "Route not found"}


@pytest.mark.django_db
def test_signup_verify_and_login_flow(client):
    res = client.post(
        "/api/auth/school/signup",
        {
            "schoolName": "Gamma High",
            "name": "Principal Gamma",
            "email": "gamma@school.edu",
            "password": "secret123",
        },
        format="json",
    )
    assert res.status_code == 201
    assert res.json()["success"] is True

    # Login before verification fails with 401
    res_unverified = client.post(
        "/api/auth/admin/login", {"email": "gamma@school.edu", "password": "secret123"}, format="json"
    )
    assert res_unverified.status_code == 401
    assert res_unverified.json()["message"] == "Email not verified."

    school = School.objects.get(school_name="Gamma High")
    res_verify = client.post(
        "/api/auth/school/verify-otp", {"email": "gamma@school.edu", "otp": school.otp}, format="json"
    )
    assert res_verify.status_code == 200
    assert res_verify.json()["token"]
    assert res_verify.json()["user"]["role"] == "schooladmin"

    res_login = client.post(
        "/api/auth/admin/login", {"email": "gamma@school.edu", "password": "secret123"}, format="json"
    )
    assert res_login.status_code == 200
    assert res_login.json()["user"]["_id"] == str(school.id)


@pytest.mark.django_db
def test_admin_teacher_student_parent_and_permissions(client, two_schools):
    (s1, _a1), (_s2, _a2) = two_schools
    _auth_client(client, "admin@alpha.edu", "password123", "admin")

    # Create class
    cls_res = client.post("/api/admin/classes", {"name": "10", "section": "a", "room": "101"}, format="json")
    assert cls_res.status_code == 201
    cls_id = cls_res.json()["data"]["_id"]
    assert cls_res.json()["data"]["section"] == "A"

    # Create teacher
    t_res = client.post(
        "/api/admin/teachers",
        {"name": "Teacher One", "email": "t1@alpha.edu", "classIds": [cls_id], "subjects": ["Math"]},
        format="json",
    )
    assert t_res.status_code == 201
    t_id = t_res.json()["data"]["_id"]
    t_pass = t_res.json()["tempPassword"]

    # Create student + parent
    st_res = client.post(
        "/api/admin/students",
        {
            "name": "Student One",
            "studentClass": "10",
            "section": "A",
            "rollNumber": "001",
            "parentName": "Parent One",
            "parentEmail": "p1@alpha.edu",
        },
        format="json",
    )
    assert st_res.status_code == 201
    stu_code = st_res.json()["data"]["studentId"]
    stu_pass = st_res.json()["tempPassword"]
    assert st_res.json()["parent"]["email"] == "p1@alpha.edu"

    # Assign permissions to teacher
    p_res = client.post(f"/api/permissions/{t_id}", {"permissions": ["canCreateStudent"]}, format="json")
    assert p_res.status_code == 200
    assert "canCreateStudent" in p_res.json()["data"]["permissions"]

    # Teacher login & teacher endpoints
    t_client = APIClient()
    _auth_client(t_client, "t1@alpha.edu", t_pass, "teacher")
    assert t_client.get("/api/teachers/me").status_code == 200
    my_students = t_client.get("/api/teachers/my-students")
    assert my_students.status_code == 200
    assert my_students.json()["count"] == 1

    # Teacher creates student (allowed via canCreateStudent)
    t_stu = t_client.post("/api/teachers/students", {"name": "Student Two", "studentClass": "10", "section": "A"}, format="json")
    assert t_stu.status_code == 201

    # Teacher cannot hit admin-only endpoint
    assert t_client.get("/api/admin/stats").status_code == 403

    # Student login by studentId
    s_client = APIClient()
    s_login = s_client.post("/api/auth/student/login", {"studentId": stu_code, "password": stu_pass}, format="json")
    assert s_login.status_code == 200
    s_client.credentials(HTTP_AUTHORIZATION=f"Bearer {s_login.json()['token']}")
    assert s_client.post("/api/students/mood", {"mood": "happy"}, format="json").status_code == 200

    # Tenant isolation: School B admin cannot see School A's teacher or student
    b_client = APIClient()
    _auth_client(b_client, "admin@beta.edu", "password123", "admin")
    assert b_client.get(f"/api/admin/teachers/{t_id}").status_code == 404
    assert b_client.get("/api/admin/students").json()["count"] == 0
    assert b_client.get("/api/admin/classes").json()["count"] == 0


@pytest.mark.django_db
def test_deactivated_user_rejected(client, two_schools):
    (_s1, a1), _ = two_schools
    a1.is_active = False
    a1.save()
    res = client.post("/api/auth/admin/login", {"email": "admin@alpha.edu", "password": "password123"}, format="json")
    assert res.status_code == 403
    assert res.json()["message"] == "Account deactivated."
