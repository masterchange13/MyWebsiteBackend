from django.core.exceptions import ValidationError
from django.db import models


class Release(models.Model):
    version = models.CharField(max_length=60, unique=True)
    title = models.CharField(max_length=200)
    title_en = models.CharField(max_length=200, blank=True)
    content = models.TextField(max_length=30000)
    content_en = models.TextField(max_length=30000, blank=True)
    kind = models.CharField(max_length=16, choices=[('added', '新增'), ('improved', '优化'), ('fixed', '修复'), ('security', '安全')], default='added')
    release_date = models.DateField()
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-release_date', '-pk']

    def clean(self):
        super().clean()
        if self.is_published and (not self.title_en.strip() or not self.content_en.strip()):
            raise ValidationError('发布前请补全中文与英文标题和变更内容。')
