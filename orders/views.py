from django.db import transaction
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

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
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return queryset

    def get_permissions(self):
        if self.action in ("update", "partial_update", "destroy"):
            return [IsAuthenticated(), IsAdminRole()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        with transaction.atomic():
            order = serializer.save(customer=self.request.user, status=OrderStatus.PENDING)
            order_pk = order.pk
            transaction.on_commit(
                lambda: send_order_notification.delay(order_pk, "created")
            )

    @action(detail=True, methods=["post"], url_path="status")
    def change_status(self, request, pk=None):
        order = self.get_object()  # 404 لو الطلب مش ظاهر للمستخدم
        payload = StatusChangeSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        order = services.change_status(order.pk, payload.validated_data["status"], request.user)
        return Response(OrderSerializer(order).data)
