# Star export

Written by `scripts/export_star.py` out of the app's own database (`db.sqlite3`). No row is typed by hand; an empty table is written with its header and says 0 rows.

| file | table | rows | columns |
| --- | --- | --- | --- |
| `dim_accounts_user` | accounts_user | 6 | id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined, role |
| `auth_group` | auth_group | 0 | id, name |
| `auth_group_permissions` | auth_group_permissions | 0 | id, group_id, permission_id |
| `auth_permission` | auth_permission | 32 | id, content_type_id, codename, name |
| `django_admin_log` | django_admin_log | 0 | id, object_id, object_repr, action_flag, change_message, content_type_id, user_id, action_time |
| `orders_order` | orders_order | 8 | id, title, notes, scheduled_at, status, created_at, updated_at, customer_id |

Fact tables keep the grain of their source table: one row per record. Dimension tables are the tables marked `dim_`; join them on the id column they share with the fact table (`party_id`, `invoice_id`, `code`, ...).
