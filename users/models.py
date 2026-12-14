import os
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver


def validate_image_size(image):
    """Валидатор максимального размера загружаемого фото (до 5 МБ)"""
    max_size_mb = 5
    if image.size > max_size_mb * 1024 * 1024:
        raise ValidationError(
            f"Размер изображения не должен превышать {max_size_mb} МБ."
        )


class UserManager(BaseUserManager):
    """Менеджер пользователей с авторизацией по email."""

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Необходимо указать email.")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("age", 25)
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Модель профиля пользователя платформы знакомств"""

    class Gender(models.TextChoices):
        MALE = "M", "Мужской"
        FEMALE = "F", "Женский"

    class RelationshipStatus(models.TextChoices):
        LOOKING = "looking", "В активном поиске"
        DATING = "dating", "Встречаюсь"
        MARRIED = "married", "В браке"
        COMPLICATED = "complicated", "Всё сложно"

    username = None
    email = models.EmailField("Email", unique=True)
    first_name = models.CharField("Имя", max_length=150)
    last_name = models.CharField("Фамилия", max_length=150)
    middle_name = models.CharField(
        "Отчество", max_length=150, blank=True, default=""
    )
    gender = models.CharField(
        "Пол", max_length=1, choices=Gender.choices, default=Gender.MALE
    )
    age = models.PositiveSmallIntegerField(
        "Возраст",
        default=18,
        validators=[
            MinValueValidator(18, message="Регистрация доступна с 18 лет."),
            MaxValueValidator(120, message="Укажите корректный возраст."),
        ],
    )
    city = models.CharField("Город", max_length=100, db_index=True)
    hobbies = models.TextField("Увлечения", blank=True, default="")
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=RelationshipStatus.choices,
        default=RelationshipStatus.LOOKING,
        db_index=True,
    )
    # Настройки приватности и контактные данные (раскрываются при взаимном лайке)
    is_private = models.BooleanField(
        "Скрывать контакты до взаимного лайка", default=True
    )
    show_age = models.BooleanField("Показывать возраст", default=True)
    contact_info = models.CharField(
        "Контакты (Telegram / Телефон)", max_length=255, blank=True, default=""
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    objects = UserManager()

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"
        ordering = ["-date_joined"]

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.email})"


class UserPhoto(models.Model):
    """Фотогалерея пользователя с выбором заглавной фотографии"""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="photos",
        verbose_name="Пользователь",
    )
    image = models.ImageField(
        "Фотография",
        upload_to="users/photos/%Y/%m/",
        validators=[validate_image_size],
    )
    is_main = models.BooleanField("Заглавная фотография", default=False)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Фотография пользователя"
        verbose_name_plural = "Фотографии пользователей"
        ordering = ["-is_main", "-uploaded_at"]

    def save(self, *args, **kwargs):
        # Гарантия, что у пользователя только одно заглавное фото
        if self.is_main:
            UserPhoto.objects.filter(user=self.user, is_main=True).exclude(
                pk=self.pk
            ).update(is_main=False)
        elif not UserPhoto.objects.filter(user=self.user, is_main=True).exclude(
            pk=self.pk
        ).exists():
            self.is_main = True
        super().save(*args, **kwargs)


@receiver(post_delete, sender=UserPhoto)
def delete_photo_file_on_record_delete(sender, instance, **kwargs):
    """Удаление файла изображения с диска при удалении записи из БД"""
    if instance.image and os.path.isfile(instance.image.path):
        os.remove(instance.image.path)


class Interaction(models.Model):
    """Модель взаимодействия Лайк / Дизлайк между пользователями"""

    class Action(models.TextChoices):
        LIKE = "like", "Лайк"
        DISLIKE = "dislike", "Дизлайк"

    from_user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="sent_interactions",
        verbose_name="Кто оценил",
    )
    to_user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="received_interactions",
        verbose_name="Кого оценили",
    )
    action = models.CharField(
        "Действие", max_length=10, choices=Action.choices
    )
    created_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Взаимодействие"
        verbose_name_plural = "Взаимодействия"
        unique_together = ("from_user", "to_user")
        ordering = ["-created_at"]

    def clean(self):
        if self.from_user_id == self.to_user_id:
            raise ValidationError("Нельзя поставить оценку самому себе.")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class ProfileViewHistory(models.Model):
    """История просмотренных профилей"""

    viewer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="viewed_profiles",
        verbose_name="Кто смотрел",
    )
    viewed_user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="profile_views",
        verbose_name="Чей профиль смотрели",
    )
    viewed_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "История просмотра"
        verbose_name_plural = "История просмотров"
        unique_together = ("viewer", "viewed_user")
        ordering = ["-viewed_at"]


class DateInvitation(models.Model):
    """Приглашения на свидание / обмен контактами при взаимном лайке"""

    class InvitationStatus(models.TextChoices):
        PENDING = "pending", "Ожидает ответа"
        ACCEPTED = "accepted", "Принято"
        DECLINED = "declined", "Отклонено"

    sender = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="sent_invitations",
        verbose_name="Отправитель",
    )
    receiver = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="received_invitations",
        verbose_name="Получатель",
    )
    message = models.TextField("Текст приглашения")
    status = models.CharField(
        "Статус приглашения",
        max_length=15,
        choices=InvitationStatus.choices,
        default=InvitationStatus.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Приглашение на свидание"
        verbose_name_plural = "Приглашения на свидание"
        ordering = ["-created_at"]

    def clean(self):
        if self.sender_id == self.receiver_id:
            raise ValidationError("Нельзя отправить приглашение самому себе.")
        # Проверяем наличие взаимного лайка
        has_mutual_like = (
            Interaction.objects.filter(
                from_user=self.sender,
                to_user=self.receiver,
                action=Interaction.Action.LIKE,
            ).exists()
            and Interaction.objects.filter(
                from_user=self.receiver,
                to_user=self.sender,
                action=Interaction.Action.LIKE,
            ).exists()
        )
        if not has_mutual_like:
            raise ValidationError(
                "Приглашение на свидание доступно только при взаимном лайке."
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
