# API الطلبات والحجوزات

API بسيط لإدارة الطلبات والحجوزات، فيه صلاحيات لكل دور، وحالة لكل طلب، وإشعارات بتتبعت في الخلفية، وحد لعدد الطلبات لكل مستخدم.

## الأدوار

- **العميل (customer)**: بيسجل حساب جديد لنفسه، يعمل طلب، يشوف طلباته بس، ويقدر يلغي طلبه وهو لسه في الانتظار.
- **الموظف (staff)**: يشوف كل الطلبات، ويغير حالتها.
- **المدير (admin)**: كل حاجة. بيعدل بيانات الطلب ويحذفه، وبيدير المستخدمين (يضيف موظفين، ويقفل حسابات).

## حالات الطلب

```
في الانتظار (pending) -> مؤكد (confirmed) -> قيد التنفيذ (in_progress) -> مكتمل (completed)
        |                      |
        v                      v
     ملغي (cancelled)      ملغي (cancelled)
```

أي انتقال غير ده بيترفض.

## الإشعارات

- كل ما الطلب يتعمل أو تتغير حالته، بيتبعت إشعار في الخلفية عن طريق طابور (Celery).
- الإشعار بيتسجل في قاعدة البيانات، والعميل يشوفه في `/api/notifications/`.
- لو العميل عنده إيميل، بيتبعت له كمان.

## حد عدد الطلبات

- كل مستخدم ليه حد لعدد الطلبات في الدقيقة (الافتراضي 60 في الدقيقة).
- الحد بيتحدد من المتغير `PER_USER_RATE_LIMIT` في ملف `.env`.
- لو تجاوز الحد، الرد بيكون `429` ومعاه `Retry-After`.

## تشغيل المشروع بـ Docker (الطريقة المنصوحة)

1. انسخ ملف الإعدادات:
   ```
   cp .env.example .env
   ```
   وغيّر `SECRET_KEY` لقيمة طويلة وعشوائية.
2. شغّل الخدمات:
   ```
   docker compose up --build
   ```
   ده بيشغل PostgreSQL وRedis والـ API على `http://localhost:8000` وعامل Celery.
3. اعمل مدير (أول مرة بس):
   ```
   docker compose exec web python manage.py createsuperuser
   ```
   أي سوبر يوزر بيتسجل تلقائياً كمدير.

## تشغيل محلي من غير Docker

1. عمل بيئة Python وتثبيت المكتبات:
   ```
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. لو مش هتستخدم PostgreSQL، سيب `DATABASE_URL` فاضي وهيستخدم SQLite تلقائياً.
3. نفّذ الترحيلات وشغّل السيرفر:
   ```
   python manage.py migrate
   python manage.py runserver
   ```
4. لو عايز الإشعارات تتنفذ في الخلفية، لازم Redis شغال و Celery worker:
   ```
   celery -A config worker -l info
   ```
   وفي الاختبارات مش محتاج Redis ولا worker، لأن المهام بتتنفذ فوراً.

## تشغيل الاختبارات

```
pytest
```

الاختبارات بتغطي: التسجيل والدخول والتوكن، الصلاحيات لكل دور، انتقالات الحالة، الإشعارات، وحد عدد الطلبات.

## قائمة الـ Endpoints

كل الطلبات المحمية لازم تبعت الهيدر: `Authorization: Bearer <access token>`

### الحسابات

| الطريقة | المسار | مين يقدر | الوصف |
| --- | --- | --- | --- |
| POST | `/api/auth/register/` | الكل | تسجيل عميل جديد |
| POST | `/api/auth/login/` | الكل | تسجيل الدخول وإرجاع توكنات |
| POST | `/api/auth/refresh/` | الكل | تجديد توكن الدخول |
| GET | `/api/auth/me/` | المسجل | بيانات المستخدم الحالي |
| GET | `/api/users/` | المدير | قائمة المستخدمين |
| POST | `/api/users/` | المدير | إضافة مستخدم بدور معين |
| GET | `/api/users/{id}/` | المدير | تفاصيل مستخدم |
| PATCH | `/api/users/{id}/` | المدير | تعديل الدور أو قفل الحساب (`is_active`) |

### الطلبات

| الطريقة | المسار | مين يقدر | الوصف |
| --- | --- | --- | --- |
| GET | `/api/orders/` | الكل حسب الدور | العميل يشوف طلباته، الموظف والمدير يشوفوا الكل. فلتر: `?status=pending` |
| POST | `/api/orders/` | المسجل | إنشاء طلب (بيبدأ "في الانتظار") |
| GET | `/api/orders/{id}/` | حسب الدور | تفاصيل طلب |
| PATCH | `/api/orders/{id}/` | المدير | تعديل العنوان أو الملاحظات أو ميعاد الحجز |
| DELETE | `/api/orders/{id}/` | المدير | حذف طلب |
| POST | `/api/orders/{id}/status/` | حسب الدور | تغيير الحالة. الجسم: `{"status": "confirmed"}` |

### الإشعارات

| الطريقة | المسار | مين يقدر | الوصف |
| --- | --- | --- | --- |
| GET | `/api/notifications/` | المسجل | إشعاراتي |
| GET | `/api/notifications/{id}/` | المسجل | تفاصيل إشعار |
| POST | `/api/notifications/{id}/read/` | المسجل | تعليم الإشعار إنه اتقرأ |

## ملاحظات

- التسجيل العام بيعمل عملاء بس. الدور بيتحدد من المدير.
- الصفحات بتتقسم 20 عنصر في الصفحة (`?page=2`).
- الاختبارات اتكتبت عشان تشتغل على SQLite محلياً. اختبر على PostgreSQL من خلال Docker قبل النشر.

## النسخة المستضافة

الـ API شغال على: https://django-orders-bookings-api.vercel.app

قاعدة البيانات PostgreSQL مستضافة، والترحيلات متطبقة عليها. في النسخة المستضافة مفيش Redis ولا Celery worker، فالإشعارات بتتنفذ في نفس الطلب (`CELERY_TASK_ALWAYS_EAGER`) وبتتسجل في قاعدة البيانات زي ما هي.

الصفحة الرئيسية `/` بتعرض وصف الخدمة وحالة قاعدة البيانات، و`/api/` بترجع نفس الوصف في JSON.

حسابات البداية (كلها بنفس كلمة السر `Start12345!`، وغيّرها قبل الاستخدام الحقيقي):

| المستخدم | الدور |
| --- | --- |
| `client` | عميل |
| `staff` | موظف |
| `admin` | مدير |

تسجيل الدخول: `POST /api/auth/login/` بالجسم `{"username": "client", "password": "Start12345!"}`، وبعدها ابعت `Authorization: Bearer <access>`.

## English summary

A REST API for orders and bookings built with Django and Django REST Framework. Customers register, create orders and see only their own; staff see every order and move it through the status flow; admins also edit and delete orders and manage users and roles. Order status follows a fixed flow (pending → confirmed → in progress → completed, with cancellation from pending or confirmed) and any other transition is rejected. Every change writes a notification, sent through a Celery queue when a broker is configured and inline otherwise, and stored for the customer to read. Each user has a request rate limit that answers 429 with `Retry-After`. PostgreSQL through `DATABASE_URL` (SQLite locally), Docker Compose for Postgres + Redis + the API + a worker, JWT authentication, and 51 tests covering auth, permissions, status transitions, notifications and throttling.

Run it:

```
docker compose up --build
docker compose exec web python manage.py createsuperuser
```

Live instance: https://django-orders-bookings-api.vercel.app (the home page describes the service and shows the database status; `/api/` returns the same as JSON). Starter accounts are `client`, `staff` and `admin` with password `Start12345!` - change them before real use.
