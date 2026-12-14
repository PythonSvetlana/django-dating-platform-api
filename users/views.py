import random

from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    DateInvitation,
    Interaction,
    ProfileViewHistory,
    User,
    UserPhoto,
)
from .serializers import (
    DateInvitationSerializer,
    IncomingLikeSerializer,
    InteractionCreateSerializer,
    InteractionHistorySerializer,
    ProfileViewHistorySerializer,
    UserPhotoSerializer,
    UserProfileSerializer,
    UserRegistrationSerializer,
    UserUpdateSerializer,
)


def get_optimized_users_queryset():
    """К5: Оптимизированный QuerySet с предзагрузкой фото и подсчётом лайков."""
    return User.objects.prefetch_related("photos").annotate(
        likes_count=Count(
            "received_interactions",
            filter=Q(
                received_interactions__action=Interaction.Action.LIKE
            ),
            distinct=True,
        )
    )


def get_mutual_likes_ids(user):
    """Возвращает множество ID пользователей, с которыми есть взаимный лайк."""
    liked_by_me = set(
        Interaction.objects.filter(
            from_user=user, action=Interaction.Action.LIKE
        ).values_list("to_user_id", flat=True)
    )
    liked_me = set(
        Interaction.objects.filter(
            to_user=user, action=Interaction.Action.LIKE
        ).values_list("from_user_id", flat=True)
    )
    return liked_by_me & liked_me


class RegisterAPIView(generics.CreateAPIView):
    """Регистрация нового пользователя через email."""

    queryset = User.objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]


class MyProfileAPIView(generics.RetrieveUpdateAPIView):
    """Просмотр и редактирование собственного профиля."""

    def get_object(self):
        return get_optimized_users_queryset().get(pk=self.request.user.pk)

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return UserUpdateSerializer
        return UserProfileSerializer


class UserPhotoUploadAPIView(generics.ListCreateAPIView):
    """Загрузка фото в галерею текущего пользователя."""

    serializer_class = UserPhotoSerializer
    parser_classes = [MultiPartParser, FormParser]

    def get_queryset(self):
        return UserPhoto.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class UserPhotoDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """Установка заглавного фото или удаление фотографии (удаляет файл с диска)."""

    serializer_class = UserPhotoSerializer

    def get_queryset(self):
        return UserPhoto.objects.filter(user=self.request.user)


class RandomProfileAPIView(APIView):
    """
    Просмотр случайного профиля с предварительными фильтрами:
    ?gender=F&min_age=20&max_age=30&city=Москва&status=looking
    """

    def get(self, request):
        queryset = get_optimized_users_queryset().exclude(pk=request.user.pk)

        gender = request.query_params.get("gender")
        min_age = request.query_params.get("min_age")
        max_age = request.query_params.get("max_age")
        city = request.query_params.get("city")
        rel_status = request.query_params.get("status")

        if gender:
            queryset = queryset.filter(gender=gender)
        if min_age and min_age.isdigit():
            queryset = queryset.filter(age__gte=int(min_age))
        if max_age and max_age.isdigit():
            queryset = queryset.filter(age__lte=int(max_age))
        if city:
            queryset = queryset.filter(city__icontains=city)
        if rel_status:
            queryset = queryset.filter(status=rel_status)

        total = queryset.count()
        if total == 0:
            return Response(
                {"detail": "Подходящие анкеты не найдены."},
                status=status.HTTP_404_NOT_FOUND,
            )

        random_index = random.randint(0, total - 1)
        target_user = queryset[random_index]

        # Записываем факт просмотра в историю (К3)
        ProfileViewHistory.objects.update_or_create(
            viewer=request.user, viewed_user=target_user
        )

        serializer = UserProfileSerializer(
            target_user,
            context={
                "request": request,
                "mutual_likes_ids": get_mutual_likes_ids(request.user),
            },
        )
        return Response(serializer.data)


class UserDetailAPIView(APIView):
    """Просмотр конкретного профиля по ID с записью в историю просмотров."""

    def get(self, request, pk):
        target_user = get_object_or_404(get_optimized_users_queryset(), pk=pk)
        if target_user != request.user:
            ProfileViewHistory.objects.update_or_create(
                viewer=request.user, viewed_user=target_user
            )

        serializer = UserProfileSerializer(
            target_user,
            context={
                "request": request,
                "mutual_likes_ids": get_mutual_likes_ids(request.user),
            },
        )
        return Response(serializer.data)


class InteractAPIView(APIView):
    """Поставить Лайк или Дизлайк пользователю с проверкой взаимности."""

    def post(self, request, pk):
        target_user = get_object_or_404(User, pk=pk)
        if target_user == request.user:
            return Response(
                {"detail": "Нельзя оценить собственный профиль."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = InteractionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        action = serializer.validated_data["action"]

        Interaction.objects.update_or_create(
            from_user=request.user,
            to_user=target_user,
            defaults={"action": action},
        )

        is_match = False
        if action == Interaction.Action.LIKE:
            is_match = Interaction.objects.filter(
                from_user=target_user,
                to_user=request.user,
                action=Interaction.Action.LIKE,
            ).exists()

        return Response(
            {
                "detail": "Взаимодействие сохранено.",
                "action": action,
                "is_match": is_match,
                "contacts": target_user.contact_info if is_match else None,
            },
            status=status.HTTP_200_OK,
        )


class ViewHistoryListAPIView(generics.ListAPIView):
    """К3: Список просмотренных пользователем профилей."""

    serializer_class = ProfileViewHistorySerializer

    def get_queryset(self):
        return ProfileViewHistory.objects.filter(
            viewer=self.request.user
        ).select_related("viewed_user").prefetch_related("viewed_user__photos")


class LikedUsersListAPIView(generics.ListAPIView):
    """К3: Список понравившихся пользователей."""

    serializer_class = InteractionHistorySerializer

    def get_queryset(self):
        return (
            Interaction.objects.filter(
                from_user=self.request.user, action=Interaction.Action.LIKE
            )
            .select_related("to_user")
            .prefetch_related("to_user__photos")
        )


class DislikedUsersListAPIView(generics.ListAPIView):
    """К3: Список непонравившихся пользователей."""

    serializer_class = InteractionHistorySerializer

    def get_queryset(self):
        return (
            Interaction.objects.filter(
                from_user=self.request.user, action=Interaction.Action.DISLIKE
            )
            .select_related("to_user")
            .prefetch_related("to_user__photos")
        )


class IncomingLikesListAPIView(generics.ListAPIView):
    """К3: История входящих лайков профиля текущего пользователя."""

    serializer_class = IncomingLikeSerializer

    def get_queryset(self):
        return (
            Interaction.objects.filter(
                to_user=self.request.user, action=Interaction.Action.LIKE
            )
            .select_related("from_user")
            .prefetch_related("from_user__photos")
        )


class DateInvitationListCreateAPIView(generics.ListCreateAPIView):
    """К3: Список приглашений на свидание и отправка нового приглашения."""

    serializer_class = DateInvitationSerializer

    def get_queryset(self):
        return DateInvitation.objects.filter(
            Q(sender=self.request.user) | Q(receiver=self.request.user)
        ).select_related("sender", "receiver")


class DateInvitationRespondAPIView(APIView):
    """К3: Принятие или отклонение полученного приглашения на свидание."""

    def patch(self, request, pk):
        invitation = get_object_or_404(
            DateInvitation, pk=pk, receiver=request.user
        )
        new_status = request.data.get("status")
        if new_status not in (
            DateInvitation.InvitationStatus.ACCEPTED,
            DateInvitation.InvitationStatus.DECLINED,
        ):
            return Response(
                {"detail": "Допустимые статусы: accepted или declined."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        invitation.status = new_status
        invitation.save()
        return Response(DateInvitationSerializer(invitation).data)
