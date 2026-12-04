from rest_framework import serializers

from .models import Order, OrderStatus


class OrderSerializer(serializers.ModelSerializer):
    customer = serializers.PrimaryKeyRelatedField(read_only=True)
    customer_username = serializers.CharField(source="customer.username", read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "customer",
            "customer_username",
            "title",
            "notes",
            "scheduled_at",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "customer", "customer_username", "status", "created_at", "updated_at"]


class StatusChangeSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=OrderStatus.choices)
