"""
URL patterns for the advisor app.
Includes Login, Signup, and Logout routes.
"""
from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('recommendation/', views.recommendation_page, name='recommendation'),
    path('accessories/', views.accessories_page, name='accessories'),
    path('ai-agent/', views.ai_agent_page, name='ai_agent'),
    path('api/chat/', views.chat_api, name='chat_api'),

    # User Authentication (Database Login / Register)
    path('login/', views.login_user, name='login'),
    path('signup/', views.signup_user, name='signup'),
    path('logout/', views.logout_user, name='logout'),
]
