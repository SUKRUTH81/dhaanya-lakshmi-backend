from django.db import models


class LicenseKey(models.Model):
    key = models.CharField(max_length=128, unique=True)
    is_active = models.BooleanField(default=True)
    bound_android_id = models.CharField(max_length=128, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.key


class Farmer(models.Model):
    name = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    android_id = models.CharField(max_length=128, unique=True)
    license_key = models.CharField(max_length=128, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.android_id


class Crop(models.Model):
    farmer = models.ForeignKey(Farmer, on_delete=models.CASCADE, related_name="crops")
    mobile_id = models.BigIntegerField()
    crop_name = models.CharField(max_length=120)
    season = models.CharField(max_length=60, blank=True)
    start_date = models.BigIntegerField(default=0)
    updated_at = models.BigIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["farmer", "mobile_id"], name="unique_crop_per_farmer_mobile_id")
        ]


class Investment(models.Model):
    crop = models.ForeignKey(Crop, on_delete=models.CASCADE, related_name="investments")
    mobile_id = models.BigIntegerField()
    category = models.CharField(max_length=120)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    date = models.BigIntegerField(default=0)
    note = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["crop", "mobile_id"], name="unique_investment_per_crop_mobile_id")
        ]


class Loan(models.Model):
    crop = models.ForeignKey(Crop, on_delete=models.CASCADE, related_name="loans")
    mobile_id = models.BigIntegerField()
    source = models.CharField(max_length=120)
    principal = models.DecimalField(max_digits=14, decimal_places=2)
    interest_rate = models.DecimalField(max_digits=8, decimal_places=2)
    date_taken = models.BigIntegerField(default=0)
    remaining_principal = models.DecimalField(max_digits=14, decimal_places=2)
    is_closed = models.BooleanField(default=False)
    updated_at = models.BigIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["crop", "mobile_id"], name="unique_loan_per_crop_mobile_id")
        ]


class LoanPayment(models.Model):
    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name="payments")
    mobile_id = models.BigIntegerField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    payment_date = models.BigIntegerField(default=0)
    income_source = models.CharField(max_length=120, blank=True)
    note = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["loan", "mobile_id"], name="unique_payment_per_loan_mobile_id")
        ]


class Income(models.Model):
    crop = models.ForeignKey(Crop, on_delete=models.CASCADE, related_name="income_entries")
    mobile_id = models.BigIntegerField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    date = models.BigIntegerField(default=0)
    source = models.CharField(max_length=120, blank=True)
    note = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["crop", "mobile_id"], name="unique_income_per_crop_mobile_id")
        ]


class SyncAudit(models.Model):
    farmer = models.ForeignKey(Farmer, on_delete=models.CASCADE, related_name="sync_events")
    payload = models.JSONField(default=dict)
    synced_at = models.DateTimeField(auto_now_add=True)
