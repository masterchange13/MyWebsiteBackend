from django.db import models


class AuditLog(models.Model):
    actor = models.ForeignKey('users.User', null=True, on_delete=models.SET_NULL)
    actor_name = models.CharField(max_length=255)
    resource = models.CharField(max_length=40)
    object_id = models.CharField(max_length=64, blank=True)
    object_label = models.CharField(max_length=255, blank=True)
    action = models.CharField(max_length=20)
    fields = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']
