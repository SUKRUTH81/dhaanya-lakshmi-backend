import time
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from farming.auth import decode_license_token, generate_license_token
from farming.models import Crop, Farmer, Income, Investment, LicenseKey, Loan, LoanPayment, SyncAudit
from farming.serializers import ActivateLicenseSerializer, ValidateLicenseSerializer


class HealthView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({"ok": True, "timestamp": int(time.time())})


class ActivateLicenseView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = ActivateLicenseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        android_id = serializer.validated_data["android_id"].strip()
        license_key_value = serializer.validated_data["license_key"].strip()
        default_key = (getattr(settings, "DEFAULT_LICENSE_KEY", "") or "").strip()
        if default_key and license_key_value == default_key:
            license_key, _ = LicenseKey.objects.get_or_create(
                key=default_key,
                defaults={"is_active": True},
            )
        else:
            license_key = LicenseKey.objects.filter(key=license_key_value, is_active=True).first()
        if not license_key:
            return Response({"detail": "Invalid license key"}, status=status.HTTP_403_FORBIDDEN)

        if license_key.bound_android_id and license_key.bound_android_id != android_id:
            return Response(
                {"detail": "License key already bound to another device"},
                status=status.HTTP_403_FORBIDDEN,
            )

        if not license_key.bound_android_id:
            license_key.bound_android_id = android_id
            license_key.save(update_fields=["bound_android_id"])

        Farmer.objects.update_or_create(
            android_id=android_id,
            defaults={"license_key": license_key_value},
        )

        expires_at_epoch = int((timezone.now() + timedelta(days=settings.LICENSE_TOKEN_TTL_DAYS)).timestamp())
        token = generate_license_token(
            android_id=android_id,
            license_key=license_key_value,
            expires_at_epoch=expires_at_epoch,
        )

        return Response({"token": token, "expires_at": expires_at_epoch})


class ValidateLicenseView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = ValidateLicenseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        android_id = serializer.validated_data["android_id"].strip()
        token = serializer.validated_data["token"]

        payload = decode_license_token(token)
        if not payload:
            return Response({"valid": False})

        payload_android_id = payload.get("android_id", "")
        payload_license_key = payload.get("license_key", "")

        if payload_android_id != android_id:
            return Response({"valid": False})

        license_key = LicenseKey.objects.filter(
            key=payload_license_key,
            is_active=True,
        ).first()
        if not license_key:
            return Response({"valid": False})

        if license_key.bound_android_id and license_key.bound_android_id != android_id:
            return Response({"valid": False})

        return Response({"valid": True})


class SyncPushView(APIView):
    def post(self, request):
        payload = request.data
        android_id = str(payload.get("android_id", "")).strip()
        if not android_id:
            return Response({"detail": "android_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        if android_id != getattr(request.user, "android_id", ""):
            return Response({"detail": "Token device mismatch"}, status=status.HTTP_400_BAD_REQUEST)

        farmer, _ = Farmer.objects.get_or_create(android_id=android_id)
        farmer.name = str(payload.get("farmer_name", farmer.name) or "").strip()
        farmer.phone = str(payload.get("farmer_phone", farmer.phone) or "").strip()
        farmer.license_key = getattr(request.user, "license_key", farmer.license_key)
        farmer.save(update_fields=["name", "phone", "license_key", "updated_at"])

        with transaction.atomic():
            crops_by_mobile = self._upsert_crops(farmer, payload.get("crops", []))
            loans_by_mobile = self._upsert_loans(crops_by_mobile, payload.get("loans", []))
            self._upsert_investments(crops_by_mobile, payload.get("investments", []))
            self._upsert_loan_payments(loans_by_mobile, payload.get("loan_payments", []))
            self._upsert_income(crops_by_mobile, payload.get("income", []))
            SyncAudit.objects.create(farmer=farmer, payload=payload)

        synced_at = int(timezone.now().timestamp() * 1000)
        return Response({"status": "ok", "synced_at": synced_at})

    def _upsert_crops(self, farmer: Farmer, items):
        existing = {crop.mobile_id: crop for crop in Crop.objects.filter(farmer=farmer)}
        for item in items or []:
            mobile_id = self._to_int(item.get("id"))
            if mobile_id is None:
                continue

            crop, _ = Crop.objects.update_or_create(
                farmer=farmer,
                mobile_id=mobile_id,
                defaults={
                    "crop_name": str(item.get("crop_name", "")).strip(),
                    "season": str(item.get("season", "")).strip(),
                    "start_date": self._to_int(item.get("start_date"), default=0),
                    "updated_at": self._to_int(item.get("updated_at"), default=0),
                },
            )
            existing[mobile_id] = crop
        return existing

    def _upsert_loans(self, crops_by_mobile, items):
        existing = {
            loan.mobile_id: loan
            for loan in Loan.objects.filter(crop__in=crops_by_mobile.values())
        }

        for item in items or []:
            mobile_id = self._to_int(item.get("id"))
            crop_mobile_id = self._to_int(item.get("crop_id"))
            crop = crops_by_mobile.get(crop_mobile_id)
            if mobile_id is None or crop is None:
                continue

            loan, _ = Loan.objects.update_or_create(
                crop=crop,
                mobile_id=mobile_id,
                defaults={
                    "source": str(item.get("source", "")).strip(),
                    "principal": self._to_decimal(item.get("principal")),
                    "interest_rate": self._to_decimal(item.get("interest_rate")),
                    "date_taken": self._to_int(item.get("date_taken"), default=0),
                    "remaining_principal": self._to_decimal(item.get("remaining_principal")),
                    "is_closed": bool(item.get("is_closed", False)),
                    "updated_at": self._to_int(item.get("updated_at"), default=0),
                },
            )
            existing[mobile_id] = loan
        return existing

    def _upsert_investments(self, crops_by_mobile, items):
        for item in items or []:
            mobile_id = self._to_int(item.get("id"))
            crop_mobile_id = self._to_int(item.get("crop_id"))
            crop = crops_by_mobile.get(crop_mobile_id)
            if mobile_id is None or crop is None:
                continue

            Investment.objects.update_or_create(
                crop=crop,
                mobile_id=mobile_id,
                defaults={
                    "category": str(item.get("category", "")).strip(),
                    "amount": self._to_decimal(item.get("amount")),
                    "date": self._to_int(item.get("date"), default=0),
                    "note": str(item.get("note", "")).strip(),
                },
            )

    def _upsert_loan_payments(self, loans_by_mobile, items):
        for item in items or []:
            mobile_id = self._to_int(item.get("id"))
            loan_mobile_id = self._to_int(item.get("loan_id"))
            loan = loans_by_mobile.get(loan_mobile_id)
            if mobile_id is None or loan is None:
                continue

            LoanPayment.objects.update_or_create(
                loan=loan,
                mobile_id=mobile_id,
                defaults={
                    "amount": self._to_decimal(item.get("amount")),
                    "payment_date": self._to_int(item.get("payment_date"), default=0),
                    "income_source": str(item.get("income_source", "")).strip(),
                    "note": str(item.get("note", "")).strip(),
                },
            )

    def _upsert_income(self, crops_by_mobile, items):
        for item in items or []:
            mobile_id = self._to_int(item.get("id"))
            crop_mobile_id = self._to_int(item.get("crop_id"))
            crop = crops_by_mobile.get(crop_mobile_id)
            if mobile_id is None or crop is None:
                continue

            Income.objects.update_or_create(
                crop=crop,
                mobile_id=mobile_id,
                defaults={
                    "amount": self._to_decimal(item.get("amount")),
                    "date": self._to_int(item.get("date"), default=0),
                    "source": str(item.get("source", "")).strip(),
                    "note": str(item.get("note", "")).strip(),
                },
            )

    @staticmethod
    def _to_int(value, default=None):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _to_decimal(value):
        try:
            return Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            return Decimal("0")
