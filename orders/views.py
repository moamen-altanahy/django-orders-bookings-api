from django.db import transaction
from django.utils.dateparse import parse_date
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from config.audit import record_from_request

from accounts.models import Role
from accounts.permissions import IsAdminRole
from notifications.tasks import send_order_notification

from . import services
from .models import Order, OrderStatus
from .serializers import OrderSerializer, StatusChangeSerializer


class OrderViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """
    - العميل: يعمل طلب ويشوف طلباته بس، ويقدر يلغي طلبه وهو في الانتظار.
    - الموظف: يشوف كل الطلبات ويغير الحالة.
    - المدير: كل حاجة، وبيعدل بيانات الطلب ويحذفه.
    """

    serializer_class = OrderSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = Order.objects.select_related("customer")
        if user.role == Role.CUSTOMER:
            queryset = queryset.filter(customer=user)
        return self.apply_filters(queryset)

    def apply_filters(self, queryset):
        """فلاتر القائمة، وكل فلتر غلط بيرجع 400 برسالة واضحة بدل نتيجة فاضية.

        من غير التحقق ده، status=typo كان بيرجع 200 بقائمة فاضية، والعميل يفتكر
        إن مفيش طلبات. الفلاتر بقت مفهرسة في الداتابيز عشان تشتغل مع بيانات كبيرة.
        """
        params = self.request.query_params

        status_filter = params.get("status")
        if status_filter:
            if status_filter not in OrderStatus.values:
                raise ValidationError(
                    {"status": f"Unknown status. Allowed: {', '.join(OrderStatus.values)}."}
                )
            queryset = queryset.filter(status=status_filter)

        search = (params.get("search") or "").strip()
        if search:
            if len(search) > 100:
                raise ValidationError({"search": "Search text must be 100 characters or fewer."})
            queryset = queryset.filter(title__icontains=search)

        date_filters = (
            ("created_after", "created_at__date__gte"),
            ("created_before", "created_at__date__lte"),
        )
        for param, lookup in date_filters:
            raw = params.get(param)
            if not raw:
                continue
            parsed = parse_date(raw)
            if parsed is None:
                raise ValidationError({param: "Use YYYY-MM-DD."})
            queryset = queryset.filter(**{lookup: parsed})

        customer_id = params.get("customer_id")
        if customer_id:
            if self.request.user.role == Role.CUSTOMER:
                raise ValidationError({"customer_id": "Only staff and admins can filter by customer."})
            if not customer_id.isdigit():
                raise ValidationError({"customer_id": "Use a numeric user id."})
            queryset = queryset.filter(customer_id=int(customer_id))

        return queryset

    def get_permissions(self):
        if self.action in ("update", "partial_update", "destroy"):
            return [IsAuthenticated(), IsAdminRole()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        with transaction.atomic():
            order = serializer.save(customer=self.request.user, status=OrderStatus.PENDING)
            order_pk = order.pk
            record_from_request(self.request, "create", "order", order_pk,
                                {"title": order.title, "status": order.status})
            transaction.on_commit(
                lambda: send_order_notification.delay(order_pk, "created")
            )

    def perform_update(self, serializer):
        order = serializer.save()
        record_from_request(self.request, "update", "order", order.pk, {"status": order.status})

    def perform_destroy(self, instance):
        pk = instance.pk
        instance.delete()
        record_from_request(self.request, "delete", "order", pk)

    @action(detail=True, methods=["post"], url_path="status")
    def change_status(self, request, pk=None):
        order = self.get_object()  # 404 لو الطلب مش ظاهر للمستخدم
        payload = StatusChangeSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        order = services.change_status(order.pk, payload.validated_data["status"], request.user)
        record_from_request(request, "status_change", "order", order.pk, {"status": order.status})
        return Response(OrderSerializer(order).data)
