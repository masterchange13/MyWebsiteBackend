from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.login),
    path('overview/', views.overview),
    path('records/<str:resource>/', views.records),
    path('records/<str:resource>/<int:object_id>/', views.record),
]
