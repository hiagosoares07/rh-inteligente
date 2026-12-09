from django.urls import path

from . import views

app_name = 'vacancies'

urlpatterns = [
    path('', views.vacancy_list, name='list'),
    path('nova/', views.vacancy_create, name='create'),
    path('<int:pk>/', views.vacancy_detail, name='detail'),
]
