# Case study: Orders and Bookings API

**Live.** https://django-orders-bookings-api.vercel.app · **Status.** https://django-orders-bookings-api.vercel.app/status ·
**Code.** https://github.com/moamen-altanahy/django-orders-bookings-api

Numbers below are from `status.json`, written by CI run 50384602351 (18 December 2026); the live status
page shows the latest run.

## The problem

A shop that takes orders or bookings has three things to get right, and small systems often get them
wrong: who is allowed to change an order, which state an order may move to next, and whether the customer
was told. Left to the client, the first becomes a missing permission check, the second becomes a status
column anyone can write, and the third becomes an email nobody sent.

## What was built

A Django REST API with JWT auth, three roles (customer, staff, admin), a fixed status flow
`pending -> confirmed -> in_progress -> completed` with cancellation from `pending` or `confirmed`, a
notification for every create and status change, a per-user rate limit, an audit row for every write, and
a documented API. A customer sees and cancels only their own orders, and only while the order is pending.

## How it is put together

Django 5.2 with DRF, SimpleJWT for tokens, Celery with a Redis broker for notifications (inline when no
broker is configured), PostgreSQL through `dj-database-url` with SQLite for local runs, Gunicorn and
WhiteNoise for serving, Docker Compose locally and Vercel for the hosted copy. Detail in
`docs/ARCHITECTURE.md`; the reasoning in `docs/DECISIONS.md`.

## The hard parts, and what was done about them

**A status column that cannot be written wrong.** The transition table is consulted inside
`transaction.atomic()`, so a request that tries `pending -> completed` gets a 400, a request that tries to
move backwards gets a 400, and two requests arriving at once cannot both succeed. Fifteen of the tests are
about permissions and transitions.

**Permissions at the object, not the list.** A queryset filter hides a record from a list but does not
stop `GET /api/orders/<someone-else's-id>/`. Each endpoint carries its own ownership check, and the suite
reads another customer's order and expects a refusal.

**Telling the customer without lying.** The notification is queued on commit, so an email can never
announce a status change that then rolls back. With no broker — the hosted copy — the task runs inline,
which is stated in the README instead of being papered over.

**An audit trail that survives the request.** Every create, status change and delete writes a row with the
actor, the record, the request id and the ip; the log is readable by an admin only, and the tests assert
both the row and the refusal for a normal user.

## Numbers, measured

| Measure | Number | Where it came from |
| --- | --- | --- |
| Tests | 74, 0 failed | pytest results in run 50384602351 |
| Coverage | 93.2% statements, branches, functions and lines | the coverage summary of that run |
| Response time | p95 67 ms over 300 requests at concurrency 15, 0 errors | the load test in that run |
| Backup | dump 30,968 bytes, 12 tables compared, 12 matched | the restore drill in that run |
| Security | per-object permissions, per-user throttle, audit rows with ip and request id | `tests/test_orders_permissions.py`, `tests/test_audit.py` |

Nothing states a count of its own any more: the badge and the page both read the number the CI run measured. The status page
shows the CI number, and the README is the thing that is out of date.

## What is deliberately not there

No staging deployment with its own database. No Redis on the hosted copy, so notifications run inline. No
server-side token revocation before expiry. Demo admin and staff accounts are disabled on the live
deployment so the API cannot be driven by a stranger with elevated rights.

---

# دراسة حالة: API للطلبات والحجوزات

**النسخة الشغالة.** https://django-orders-bookings-api.vercel.app · **صفحة الحالة.** https://django-orders-bookings-api.vercel.app/status ·
**الكود.** https://github.com/moamen-altanahy/django-orders-bookings-api

الأرقام تحت من `status.json` اللي كتبه التشغيل 50384602351 (18 ديسمبر 2026)، وصفحة الحالة بتعرض آخر تشغيل.

## المشكلة

محل بياخد طلبات أو حجوزات عنده تلات حاجات لازم يظبطهم، والأنظمة الصغيرة بتغلط فيهم: مين مسموح له يعدّل
الطلب، والطلب يتحرك لأنهي حالة بعد كده، وهل العميل اتبلغ. لو الموضوع اتساب للعميل، الأولى بتبقى check ناقص،
والتانية عمود status أي حد بيكتبه، والتالتة إيميل محدش بعته.

## إيه اللي اتبنى

API بـDjango REST فيه JWT وتلات أدوار (عميل، موظف، أدمن)، ومسار حالات ثابت
`pending -> confirmed -> in_progress -> completed` مع إلغاء من `pending` أو `confirmed`، وإشعار لكل إنشاء
ولكل تغيير حالة، وحد طلبات لكل مستخدم، وسطر تدقيق لكل كتابة، وتوثيق للـAPI. والعميل بيشوف ويلغي طلباته
بس، وطول ما الطلب `pending`.

## إزاي مبني

Django 5.2 مع DRF، وSimpleJWT للتوكنز، وCelery مع Redis broker للإشعارات (وبيشتغل inline لو مفيش broker)،
وPostgreSQL عبر `dj-database-url` وSQLite محليًا، وGunicorn وWhiteNoise للتشغيل، وDocker Compose محليًا
وVercel للنسخة المستضافة. التفاصيل في `docs/ARCHITECTURE.md` والقرارات في `docs/DECISIONS.md`.

## أصعب الحاجات، وإيه اللي اتعمل فيها

**عمود حالة مش ممكن يتكتب غلط.** جدول الانتقالات بيتشيك جوه `transaction.atomic()`، فطلب `pending -> completed`
بياخد 400، والرجوع لورا بياخد 400، وطلبين في نفس اللحظة مش ممكن ينجحوا الاتنين. خمسة عشر اختبار عن الصلاحيات
والانتقالات.

**الصلاحيات على الكائن مش على القائمة.** فلتر queryset بيخفي سجل من قائمة، لكنه مش بيمنع
`GET /api/orders/<id-بتاع-حد-تاني>/`. كل endpoint فيه check ملكية، والاختبارات بتقرأ طلب عميل تاني وبتتوقع رفض.

**تبليغ العميل من غير كدب.** الإشعار بيتحجز بعد الـcommit، فمستحيل إيميل يعلن تغيير حالة اترجع بعده. ولما مفيش
broker — النسخة المستضافة — التاسك بيشتغل inline، وده مكتوب في الـREADME مش مخفي.

**سجل تدقيق بيعيش بعد الطلب.** كل إنشاء وتغيير حالة وحذف بيكتب سطر بالفاعل والسجل وrequest id والـip؛ والسجل
بيقراه أدمن بس، والاختبارات بتتأكد من السطر ومن الرفض لمستخدم عادي.

## الأرقام، مقاسة

| المقياس | الرقم | مصدره |
| --- | --- | --- |
| الاختبارات | 74، صفر فاشل | نتائج pytest في التشغيل 50384602351 |
| التغطية | 93.2% في statements وbranches وfunctions وlines | ملخص التغطية لنفس التشغيل |
| زمن الاستجابة | p95 = 67 مللي ثانية على 300 طلب بتزامن 15، صفر أخطاء | اختبار الضغط في نفس التشغيل |
| النسخ الاحتياطي | dump بحجم 30,968 بايت، 12 جدول اتقارنوا و12 اتطابقوا | اختبار الاستعادة في نفس التشغيل |
| الأمان | صلاحيات على الكائن، حد لكل مستخدم، سطور تدقيق بالـip وrequest id | `tests/test_orders_permissions.py` و`tests/test_audit.py` |

مفيش حاجة بتكتب رقم من عندها: البادج والصفحة بيقروا الرقم اللي تشغيل الـCI قاسه. صفحة الحالة بتعرض رقم الـCI، والـREADME
هو اللي قديم.

## اللي مش موجود بالقصد

مفيش بيئة staging بقاعدة بيانات خاصة. مفيش Redis في النسخة المستضافة، فالإشعارات بتشتغل inline. مفيش إلغاء
توكن من السيرفر قبل انتهاء صلاحيته. وحسابات الأدمن والموظف التجريبية متقفلة على النسخة الشغالة عشان محدش
يشغّل الـAPI بصلاحيات عالية.
