from django.db import models


class ResearchEntry(models.Model):
    user = models.ForeignKey('users.User', on_delete=models.CASCADE, related_name='research_entries')
    kind = models.CharField(max_length=16, choices=[('paper', '论文阅读'), ('plan', '研究计划'), ('experiment', '实验记录')])
    title = models.CharField(max_length=200)
    status = models.CharField(max_length=10, default='todo', choices=[('todo', '待开始'), ('doing', '进行中'), ('done', '已完成')])
    fields = models.JSONField(default=dict)
    due_date = models.DateField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at', '-pk']


class ResearchProgress(models.Model):
    user = models.ForeignKey('users.User', on_delete=models.CASCADE, related_name='research_progress')
    lesson = models.CharField(max_length=40)
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'lesson'], name='research_user_lesson_unique')]
