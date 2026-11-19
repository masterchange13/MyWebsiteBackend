from django.db import models


class Plugin(models.Model):
    name = models.CharField(max_length=80)
    description = models.TextField(max_length=2000)
    category = models.CharField(max_length=30, default='productivity')
    target = models.CharField(max_length=1000)
    is_builtin = models.BooleanField(default=False, editable=False)
    is_published = models.BooleanField(default=True)
    requires_advanced = models.BooleanField(default=False, editable=False)
    author = models.ForeignKey('users.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='published_plugins')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_builtin', '-created_at', 'id']


class Installation(models.Model):
    user = models.ForeignKey('users.User', on_delete=models.CASCADE, related_name='plugin_installations')
    plugin = models.ForeignKey(Plugin, on_delete=models.CASCADE, related_name='installations')
    installed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'plugin'], name='unique_user_plugin')]
