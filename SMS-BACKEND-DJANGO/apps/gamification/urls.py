from django.urls import re_path
from apps.gamification import views

urlpatterns = [
    re_path(r"^gamification/badges/award/?$", views.award_badge, name="gamification-badges-award"),
    re_path(r"^gamification/badges/user/(?P<user_id>[^/]+)/?$", views.get_user_badges, name="gamification-badges-user"),
    re_path(r"^gamification/badges/me/?$", views.get_user_badges, name="gamification-badges-me"),
    re_path(r"^gamification/badges/?$", views.BadgeListCreateView.as_view(), name="gamification-badges"),
    re_path(r"^gamification/leaderboard/?$", views.get_leaderboard, name="gamification-leaderboard"),
    re_path(r"^gamification/my-rank/?$", views.get_my_rank, name="gamification-my-rank"),
    re_path(r"^gamification/star-student/?$", views.get_star_student, name="gamification-star-student"),
    re_path(r"^gamification/challenges/(?P<pk>[^/]+)/answer/?$", views.answer_challenge, name="gamification-challenge-answer"),
    re_path(r"^gamification/challenges/?$", views.ChallengeListCreateView.as_view(), name="gamification-challenges"),
    re_path(r"^gamification/mood/?$", views.MoodView.as_view(), name="gamification-mood"),
]
