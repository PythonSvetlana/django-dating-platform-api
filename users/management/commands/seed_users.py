import random
from django.core.management.base import BaseCommand
from users.models import User


class Command(BaseCommand):
    help = "Наполняет базу данных тестовыми анкетами пользователей"

    def add_arguments(self, parser):
        parser.add_argument(
            "--count",
            type=int,
            default=2000,
            help="Количество создаваемых анкет (по умолчанию 2000)",
        )

    def handle(self, *args, **options):
        count = options["count"]
        cities = ["Москва", "Санкт-Петербург", "Казань", "Екатеринбург", "Сочи"]
        hobbies_pool = [
            "Путешествия, кино, бег",
            "Книги, настольные игры, кофе",
            "Программирование, музыка, велосипед",
            "Фотография, театр, кулинария",
        ]

        users_to_create = []
        for i in range(count):
            gender = User.Gender.MALE if i % 2 == 0 else User.Gender.FEMALE
            user = User(
                email=f"mock_user_{i}_{random.randint(1000, 99999)}@example.com",
                first_name=f"Имя_{i}",
                last_name=f"Фамилия_{i}",
                gender=gender,
                age=random.randint(18, 55),
                city=random.choice(cities),
                hobbies=random.choice(hobbies_pool),
                status=User.RelationshipStatus.LOOKING,
                contact_info=f"@user_{i}",
            )
            user.set_password("testpass123")
            users_to_create.append(user)

        User.objects.bulk_create(users_to_create, batch_size=500)
        self.stdout.write(
            self.style.SUCCESS(f"Успешно создано {count} тестовых анкет.")
        )
