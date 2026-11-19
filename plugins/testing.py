"""Explicit plugin installation fixtures, used only by tests."""
from .models import Installation, Plugin


def install_tools(user, *targets):
    for target in targets:
        plugin, _ = Plugin.objects.get_or_create(is_builtin=True, target=target, defaults={
            'name': target, 'description': 'Test fixture', 'requires_advanced': target in ('/terminal', '/video'),
        })
        Installation.objects.get_or_create(user=user, plugin=plugin)
