"""
URL configuration for MyWebsiteBackend project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from users import urls as users_urls
from users import views as login_views
from config import views as config_views
from document import urls as document_urls
from to_do_list import urls as to_do_list_urls
from music import urls as music_urls
from agent import urls as agent_urls
from chat import urls as chat_urls
from chat import routing as ws_urls
from qi_men_dun_jia import urls as qmdj_urls
from decisionHelper import urls as decision_urls
from emailer import urls as emailer_urls
from file import urls as file_urls
from timetable import urls as timetable_urls

urlpatterns = [
    # urls.py
    path("csrf/", config_views.csrf),
    path("site-settings/", config_views.get_website_settings),
    path("site-settings/save/", config_views.save_website_settings),
    path("feedback/submit/", config_views.submit_feedback),
    path("feedback/list/", config_views.list_feedback),
    path("system-status/", config_views.system_status),
    path('', include('video.urls')),
    path('terminal/', include('terminal.urls')),
    path('ebooks/', include('ebooks.urls')),
    path('plugins/', include('plugins.urls')),
    path('management/', include('website_admin.urls')),
    path('research/', include('research.urls')),
    path('changelog/', include('changelog.urls')),
    path('test/', login_views.index, name='index'),
    path('admin/', admin.site.urls),
    path('users/', include(users_urls.urlpatten)),
    path('document/', include(document_urls.urlpatten)),
    path('todo/', include(to_do_list_urls.urlpatten)),
    path('timetable/', include(timetable_urls.urlpatten)),
    # music/
    path('music/', include(music_urls.urlpatten)),
    path('media/music/', include(music_urls.media_url)),
    # agent/
    path('agent/', include(agent_urls.urlpatten)),
    # chat
    path('chat/', include(chat_urls.urlpatten)),
    # qmdj
    path('qimen/', include(qmdj_urls.urlpatten)),
    # file
    path('file/', include(file_urls.urlpatten)),
    # decision
    path('decision/', include(decision_urls.urlpatterns)),
    # email
    path('email/', include(emailer_urls.urlpatterns)),
]
