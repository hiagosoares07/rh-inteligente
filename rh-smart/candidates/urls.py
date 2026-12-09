from django.urls import path

from . import views

app_name = 'candidates'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('buscar/', views.candidate_list, name='list'),
    path('importar/', views.upload_resume, name='upload'),
    path('<int:pk>/', views.candidate_detail, name='detail'),
    path('<int:pk>/arquivo/', views.resume_file, name='resume_file'),
    path('<int:pk>/excluir/', views.candidate_delete, name='delete'),
    path('gmail/', views.gmail_page, name='gmail'),
    path('gmail/conectar/', views.gmail_connect, name='gmail_connect'),
    path('gmail/callback/', views.gmail_callback, name='gmail_callback'),
    path('gmail/importar/', views.gmail_import, name='gmail_import'),
    path('gmail/desconectar/', views.gmail_disconnect, name='gmail_disconnect'),
    path('gmail/filtro/', views.gmail_filter, name='gmail_filter'),
    path('microsoft/', views.microsoft_page, name='microsoft'),
    path('microsoft/conectar/', views.microsoft_connect, name='microsoft_connect'),
    path('microsoft/callback/', views.microsoft_callback, name='microsoft_callback'),
    path('microsoft/importar/', views.microsoft_import, name='microsoft_import'),
    path('microsoft/desconectar/', views.microsoft_disconnect, name='microsoft_disconnect'),
]
