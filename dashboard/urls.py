from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.dashboard_view, name='index'),
    path('servers/add/', views.add_server, name='add_server'),
    path('servers/delete/<int:server_id>/', views.delete_server, name='delete_server'),
    path('servers/fetch/', views.fetch_server_log, name='fetch_server_log'),
    path('logs/delete/', views.delete_log, name='delete_log'),
    path('servers/edit/', views.edit_server, name='edit_server'),
]
