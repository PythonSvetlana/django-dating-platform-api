import os
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient, APITestCase

from .models import DateInvitation, Interaction, User, UserPhoto

TEMP_MEDIA = tempfile.mkdtemp()

TEST_GIF = (
    b"\x47\x49\x46\x38\x39\x61\x01\x00\x01\x00\x80\x00\x00"
    b"\x05\x04\x04\x00\x00\x00\x2c\x00\x00\x00\x00\x01\x00"
    b"\x01\x00\x00\x02\x02\x44\x01\x00\x3b"
)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class DatingPlatformTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.user1 = User.objects.create_user(
            email="alex@example.com",
            password="password123",
            first_name="Алексей",
            last_name="Смирнов",
            gender=User.Gender.MALE,
            age=27,
            city="Москва",
            contact_info="@alex_tg",
        )
        self.user2 = User.objects.create_user(
            email="elena@example.com",
            password="password123",
            first_name="Елена",
            last_name="Волкова",
            gender=User.Gender.FEMALE,
            age=25,
            city="Москва",
            contact_info="@elena_tg",
        )

    def _auth_client(self, email, password="password123"):
        client = APIClient()
        resp = client.post(
            reverse("users:token_obtain"),
            {"email": email, "password": password},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")
        return client

    def test_like_dislike_mutual_match_and_invitations(self):
        """К7: Проверка системы Лайк/Дизлайк, взаимности, историй и приглашений."""
        c1 = self._auth_client("alex@example.com")
        c2 = self._auth_client("elena@example.com")

        # 1. Просмотр случайной анкеты с фильтром по городу и полу
        random_resp = c1.get(
            f"{reverse('users:random_profile')}?gender=F&city=Москва"
        )
        self.assertEqual(random_resp.status_code, 200)
        self.assertEqual(random_resp.data["id"], self.user2.id)
        # До взаимного лайка контакты скрыты
        self.assertIsNone(random_resp.data["contact_info"])

        # Проверяем запись в истории просмотров
        views_resp = c1.get(reverse("users:view_history"))
        self.assertEqual(views_resp.data["count"], 1)

        # 2. Нельзя отправить приглашение до взаимного лайка
        bad_inv = c1.post(
            reverse("users:invitations"),
            {"receiver": self.user2.id, "message": "Пойдём пить кофе?"},
            format="json",
        )
        self.assertEqual(bad_inv.status_code, 400)

        # 3. user1 ставит лайк user2 (взаимности ещё нет)
        like1 = c1.post(
            reverse(
                "users:profile_interact", kwargs={"pk": self.user2.id}
            ),
            {"action": Interaction.Action.LIKE},
            format="json",
        )
        self.assertEqual(like1.status_code, 200)
        self.assertFalse(like1.data["is_match"])

        # 4. user2 ставит ответный лайк user1 -> возникает взаимность (is_match=True)
        like2 = c2.post(
            reverse(
                "users:profile_interact", kwargs={"pk": self.user1.id}
            ),
            {"action": Interaction.Action.LIKE},
            format="json",
        )
        self.assertEqual(like2.status_code, 200)
        self.assertTrue(like2.data["is_match"])
        self.assertEqual(like2.data["contacts"], "@alex_tg")

        # 5. Теперь user1 может отправить приглашение на свидание
        good_inv = c1.post(
            reverse("users:invitations"),
            {"receiver": self.user2.id, "message": "Пойдём пить кофе?"},
            format="json",
        )
        self.assertEqual(good_inv.status_code, 201)
        inv_id = good_inv.data["id"]

        # user2 принимает приглашение
        accept_resp = c2.patch(
            reverse("users:invitation_respond", kwargs={"pk": inv_id}),
            {"status": DateInvitation.InvitationStatus.ACCEPTED},
            format="json",
        )
        self.assertEqual(accept_resp.status_code, 200)
        self.assertEqual(accept_resp.data["status"], "accepted")

        # 6. Проверка дизлайка и попадания в список непонравившихся
        c1.post(
            reverse(
                "users:profile_interact", kwargs={"pk": self.user2.id}
            ),
            {"action": Interaction.Action.DISLIKE},
            format="json",
        )
        dislikes_resp = c1.get(reverse("users:disliked_users"))
        self.assertEqual(dislikes_resp.data["count"], 1)

    def test_photo_file_deleted_from_disk_on_record_delete(self):
        """К4: При удалении записи фото из БД файл удаляется с диска."""
        img = SimpleUploadedFile(
            "avatar.gif", TEST_GIF, content_type="image/gif"
        )
        photo = UserPhoto.objects.create(user=self.user1, image=img)
        file_path = photo.image.path
        self.assertTrue(os.path.isfile(file_path))

        photo.delete()
        self.assertFalse(os.path.isfile(file_path))
