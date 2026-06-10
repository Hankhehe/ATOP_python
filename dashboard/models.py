from django.db import models

class DebianServer(models.Model):
    """
    Model representing a Debian server to fetch ATOP logs from via SSH.
    """
    ip = models.GenericIPAddressField(unique=True, verbose_name="IP 位址")
    port = models.IntegerField(default=22, verbose_name="SSH 埠號")
    username = models.CharField(max_length=150, verbose_name="SSH 帳號")
    password = models.CharField(max_length=128, verbose_name="SSH 密碼")  # Stored plain for simplicity in local utility
    alias = models.CharField(max_length=100, blank=True, verbose_name="伺服器別名")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.alias or self.ip} ({self.ip})"
