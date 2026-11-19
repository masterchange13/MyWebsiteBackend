from django.urls import path
from . import views

urlpatterns = [
    path('access/', views.access),
    path('', views.catalog),
    path('<int:plugin_id>/', views.detail),
    path('<int:plugin_id>/install/', views.install),
]
