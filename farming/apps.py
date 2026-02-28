from django.apps import AppConfig


class FarmingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "farming"

    def ready(self) -> None:
        from django.conf import settings
        from django.db.models.signals import post_migrate

        def ensure_default_license_key(sender, **kwargs):
            if sender.name != "farming":
                return
            default_key = getattr(settings, "DEFAULT_LICENSE_KEY", "").strip()
            if not default_key:
                return

            from farming.models import LicenseKey

            LicenseKey.objects.get_or_create(
                key=default_key,
                defaults={"is_active": True},
            )

        post_migrate.connect(
            ensure_default_license_key,
            sender=self,
            dispatch_uid="farming.ensure_default_license_key",
        )
