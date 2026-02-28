from django.urls import path

from farming.views import ActivateLicenseView, HealthView, SyncPushView, ValidateLicenseView

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("license/activate/", ActivateLicenseView.as_view(), name="license-activate"),
    path("license/validate/", ValidateLicenseView.as_view(), name="license-validate"),
    path("sync/push/", SyncPushView.as_view(), name="sync-push"),
]
