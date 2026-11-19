from django.contrib import admin
from .models import Plugin, Installation


@admin.register(Plugin)
class PluginAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'author', 'is_builtin', 'is_published', 'requires_advanced']
    list_filter = ['category', 'is_builtin', 'is_published']
    search_fields = ['name', 'description']
    readonly_fields = ['is_builtin']


admin.site.register(Installation)
