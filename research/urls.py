from django.urls import path
from . import views

urlpatterns = [path('overview/', views.overview), path('entries/', views.entries),
               path('entries/<int:entry_id>/', views.entry), path('progress/<str:lesson>/', views.progress)]
