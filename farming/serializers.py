from rest_framework import serializers


class ActivateLicenseSerializer(serializers.Serializer):
    android_id = serializers.CharField(max_length=128)
    license_key = serializers.CharField(max_length=128)


class ValidateLicenseSerializer(serializers.Serializer):
    android_id = serializers.CharField(max_length=128)
    token = serializers.CharField()
