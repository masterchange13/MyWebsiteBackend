from django.urls import path
from .views import releases

urlpatterns = [path('', releases)]
