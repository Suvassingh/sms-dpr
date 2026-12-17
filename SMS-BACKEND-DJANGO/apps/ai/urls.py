from django.urls import re_path
from apps.ai import views

urlpatterns = [
    re_path(r"^ai/study-assistant/?$", views.study_assistant, name="ai-study-assistant"),
    re_path(r"^ai/generate-quiz/?$", views.generate_quiz, name="ai-generate-quiz"),
    re_path(r"^ai/summarize/?$", views.generate_summary, name="ai-summarize"),
    re_path(r"^ai/study-tips/?$", views.get_study_tips, name="ai-study-tips"),
    re_path(r"^ai/lesson-plan/?$", views.generate_lesson_plan, name="ai-lesson-plan"),
    re_path(r"^ai/report-card-comment/?$", views.generate_report_card_comment, name="ai-report-card-comment"),
    re_path(r"^ai/class-health/?$", views.get_class_health_score, name="ai-class-health"),
    re_path(r"^ai/generate-notice/?$", views.generate_notice, name="ai-generate-notice"),
    re_path(r"^ai/risk-analysis/?$", views.get_student_risk_analysis, name="ai-risk-analysis"),
    re_path(r"^ai/fee-prediction/?$", views.predict_fee_defaults, name="ai-fee-prediction"),
    re_path(r"^ai/school-context/?$", views.get_school_context, name="ai-school-context"),
    re_path(r"^ai/parent-summary/(?P<student_id>[^/]+)/?$", views.generate_parent_summary, name="ai-parent-summary"),
]
