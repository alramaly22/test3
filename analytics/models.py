from django.db import models


class Visit(models.Model):
    """One page view of a public page. No IP address and no user agent string are stored."""

    visitor_id = models.CharField(max_length=32, db_index=True)   # random id from the first-party `vid` cookie
    path = models.CharField(max_length=60)
    detail = models.CharField(max_length=40, blank=True)          # e.g. "gold-12" on package.html
    referrer = models.CharField(max_length=120, blank=True)       # referring host or utm_source ("" = direct)
    device = models.CharField(max_length=10, blank=True)          # mobile / tablet / desktop
    browser = models.CharField(max_length=20, blank=True)
    country = models.CharField(max_length=2, blank=True)          # from the hosting platform's geo header
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["path", "created_at"])]

    def __str__(self):
        return f"{self.path} @ {self.created_at:%Y-%m-%d %H:%M}"
