from django.urls import path
from . import views

urlpatterns = [
    path('', views.leaderboard, name='leaderboard'),
    path('score-entry/', views.score_entry, name='score_entry'),
    path('add-sabha/', views.add_sabha, name='add_sabha'),
    path('sabha/<int:sabha_id>/', views.sabha_detail, name='sabha_detail'),
    path('manage/', views.manage, name='manage'),
    path("healthz/", views.healthz, name="healthz"),
]