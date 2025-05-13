# serializers.py
from rest_framework import serializers
from .models import Appeal, File
from django.conf import settings


class FileSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()
    signature = serializers.CharField(required=True, write_only=True)

    class Meta:
        model = File
        fields = [
            "id",
            "file_url",
            "type",
            "category",
            "side",
            "created_datetime",
            "signature",
        ]

    def get_file_url(self, obj):
        request = self.context.get("request")
        if obj.file and hasattr(obj.file, "url"):
            # Return absolute URL using request object if available
            if request:
                return request.build_absolute_uri(obj.file.url)
            # Fallback: construct absolute URL manually
            return settings.MEDIA_URL + obj.file.name
        return None


class AppealSerializer(serializers.ModelSerializer):
    files = FileSerializer(many=True, read_only=True)
    order = serializers.SerializerMethodField()
    user = serializers.SerializerMethodField()
    signature = serializers.CharField(required=True, write_only=True)

    class Meta:
        model = Appeal
        fields = [
            "id",
            "order",
            "sum",
            "user",
            "status",
            "files",
            "created_datetime",
            "modified_datetime",
            "expiration_datetime",
            "is_repeat_payment",
            "signature",
        ]
        read_only_fields = [
            "id",
            "status",
            "user",
            "created_datetime",
            "modified_datetime",
            "expiration_datetime",
        ]

    def get_order(self, obj):
        if obj.order:
            return obj.order.id
        return None

    def get_user(self, obj):
        if obj.user:
            return obj.user.username
        return ""


class AppealStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = Appeal
        fields = ["id", "status"]
