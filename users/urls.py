from django.urls import path
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

from . import views

app_name = "users"

urlpatterns = [
    # Регистрация и JWT-авторизация по email
    path("auth/register/", views.RegisterAPIView.as_view(), name="register"),
    path("auth/token/", TokenObtainPairView.as_view(), name="token_obtain"),
    path(
        "auth/token/refresh/",
        TokenRefreshView.as_view(),
        name="token_refresh",
    ),
    # Собственный профиль и фотогалерея
    path("profile/me/", views.MyProfileAPIView.as_view(), name="my_profile"),
    path(
        "profile/photos/",
        views.UserPhotoUploadAPIView.as_view(),
        name="photo_list_create",
    ),
    path(
        "profile/photos/<int:pk>/",
        views.UserPhotoDetailAPIView.as_view(),
        name="photo_detail",
    ),
    # Поиск случайной анкеты и взаимодействия Лайк/Дизлайк
    path(
        "profiles/random/",
        views.RandomProfileAPIView.as_view(),
        name="random_profile",
    ),
    path(
        "profiles/<int:pk>/",
        views.UserDetailAPIView.as_view(),
        name="profile_detail",
    ),
    path(
        "profiles/<int:pk>/interact/",
        views.InteractAPIView.as_view(),
        name="profile_interact",
    ),
    # Списки историй, лайков, дизлайков и приглашений
    path(
        "history/views/",
        views.ViewHistoryListAPIView.as_view(),
        name="view_history",
    ),
    path(
        "history/likes/",
        views.LikedUsersListAPIView.as_view(),
        name="liked_users",
    ),
    path(
        "history/dislikes/",
        views.DislikedUsersListAPIView.as_view(),
        name="disliked_users",
    ),
    path(
        "history/incoming-likes/",
        views.IncomingLikesListAPIView.as_view(),
        name="incoming_likes",
    ),
    path(
        "invitations/",
        views.DateInvitationListCreateAPIView.as_view(),
        name="invitations",
    ),
    path(
        "invitations/<int:pk>/respond/",
        views.DateInvitationRespondAPIView.as_view(),
        name="invitation_respond",
    ),
]
