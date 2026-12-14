# Dating Platform API

REST API для платформы знакомств на базе Django и Django REST Framework. Проект реализует регистрацию и профиль пользователя с галереей фотографий, ленту анкет с фильтрацией, систему лайков/дизлайков, историю просмотров и взаимодействий, а также обмен контактами и приглашения на свидания при взаимной симпатии.

## Технологический стек

* **Backend:** Python 3.12, Django 5.x, Django REST Framework
* **Авторизация:** JWT (`djangorestframework-simplejwt`)
* **База данных:** PostgreSQL 16
* **Документация API:** OpenAPI 3.0 / Swagger (`drf-spectacular`)
* **Инфраструктура:** Docker, Docker Compose

---

## Быстрый запуск через Docker (рекомендуемый способ)

1. **Клонируйте репозиторий и перейдите в папку проекта:**
   ```bash
   git clone https://github.com/PythonSvetlana/django-dating-platform-api.git
   cd <папка-проекта>
   ```

2. **Создайте файл `.env` в корне проекта** (при необходимости скорректируйте значения):
   ```env
   SECRET_KEY=django-insecure-change-me-in-production
   DEBUG=True
   ALLOWED_HOSTS=localhost,127.0.0.1
   DB_NAME=dating_db
   DB_USER=dating_user
   DB_PASSWORD=dating_pass
   DB_HOST=db
   DB_PORT=5432
   ```

3. **Соберите образы и запустите контейнеры:**
   ```bash
   docker-compose up --build -d
   ```
   *Миграции базы данных применятся автоматически при старте веб-контейнера.*

4. **Создайте суперпользователя для доступа в админ-панель:**
   ```bash
   docker-compose exec web python manage.py createsuperuser
   ```

5. **(Опционально) Наполните базу тестовыми данными (3000 анкет и взаимодействий):**
   ```bash
   docker-compose exec web python manage.py seed_data --users 3000
   ```

---

## Доступные адреса после запуска

* **Swagger UI (интерактивная документация):** http://localhost:8000/api/docs/
* **ReDoc:** http://localhost:8000/api/redoc/
* **OpenAPI схема (JSON/YAML):** http://localhost:8000/api/schema/
* **Админ-панель Django:** http://localhost:8000/admin/

---

## Основные эндпоинты API

| Метод | Эндпоинт | Описание |
| :--- | :--- | :--- |
| `POST` | `/api/auth/register/` | Регистрация нового пользователя |
| `POST` | `/api/auth/token/` | Получение пары JWT-токенов (`access`, `refresh`) |
| `GET, PATCH` | `/api/users/me/` | Просмотр и редактирование своего профиля |
| `POST` | `/api/users/me/photos/` | Загрузка фотографии в профиль |
| `GET` | `/api/users/` | Список анкет с фильтрацией по полу, возрасту, городу и статусу |
| `GET` | `/api/users/{id}/` | Просмотр анкеты пользователя (фиксируется в истории просмотров) |
| `POST` | `/api/users/{id}/interact/` | Поставить лайк (`like`) или дизлайк (`dislike`) пользователю |
| `GET` | `/api/history/views/` | История просмотренных профилей |
| `GET` | `/api/history/likes/` | Список понравившихся пользователей |
| `GET` | `/api/history/dislikes/` | Список непонравившихся пользователей |
| `GET` | `/api/history/incoming-likes/` | История входящих лайков профиля |
| `GET, POST` | `/api/invitations/` | Список и отправка приглашений на свидание (только при взаимном лайке) |
| `POST` | `/api/invitations/{id}/respond/` | Принять или отклонить приглашение на свидание |

---

## Локальный запуск без Docker

1. Создайте и активируйте виртуальное окружение:
   ```bash
   python -m venv venv
   source venv/bin/activate  # для Linux/macOS
   venv\Scripts\activate     # для Windows
   ```
2. Установите зависимости:
   ```bash
   pip install -r requirements.txt
   ```
3. Примените миграции и запустите сервер разработки:
   ```bash
   python manage.py migrate
   python manage.py runserver
   ```

---

## Запуск тестов

Для запуска автоматических тестов выполните команду:
```bash
docker-compose exec web python manage.py test
```
Или локально:
```bash
python manage.py test
```
