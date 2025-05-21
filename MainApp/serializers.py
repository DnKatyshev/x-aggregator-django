from rest_framework import serializers

from MainApp.models import Currencies, Assets, Banks


class AssetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Assets
        fields = (
            "name",
            "code",
        )


class BankSerializer(serializers.ModelSerializer):
    country = serializers.SerializerMethodField()

    class Meta:
        model = Banks
        fields = (
            "name",
            "code",
            "code_nspk",
            "country",
        )

    def get_country(self, obj):
        if obj.country:
            return {
                "name": obj.country.name,
                "code": obj.country.code,
            }
        return None


class CurrencySerializer(serializers.ModelSerializer):
    asset = AssetSerializer(read_only=True)
    bank = BankSerializer(read_only=True)

    class Meta:
        model = Currencies
        fields = (
            "id",
            "code",
            "name",
            "asset",
            "bank",
        )
        read_only_fields = fields
