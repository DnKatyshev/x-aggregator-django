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
            "code",
            "file_url",
            "type",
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


class FileFromCodeField(serializers.CharField):
    def to_internal_value(self, data):
        code = super().to_internal_value(data)
        try:
            return File.objects.get(code=code)
        except File.DoesNotExist:
            raise serializers.ValidationError("Invalid file code or file not found.") from None


class AppealSerializer(serializers.ModelSerializer):
    files = serializers.ListField(child=FileFromCodeField(), required=False, allow_empty=True, write_only=True)
    files_info = FileSerializer(many=True, read_only=True)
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
            "files_info",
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
            "files_info",
        ]

    def get_order(self, obj):
        if obj.order:
            return obj.order.id
        return None

    def get_user(self, obj):
        if obj.user:
            return obj.user.username
        return ""

    def create(self, validated_data):
        file_objs = validated_data.pop("files", [])
        
        appeal = Appeal.objects.create(**validated_data)
        if file_objs:
            appeal.files.set(file_objs)
        return appeal


class AppealStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = Appeal
        fields = ["id", "status"]
