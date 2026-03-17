from django.urls import path
from . import views

urlpatterns = [
    # ==================== PUBLIC ROUTES ====================
    path('', views.home_view, name='home'),
    path('blogs/', views.blog_list_view, name='blog_list'),
    path('category/<slug:slug>/', views.category_blogs_view, name='category_blogs'),
    
    # ==================== AUTHENTICATION ROUTES ====================
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    
    # ==================== USER DASHBOARD ====================
    path('dashboard/', views.dashboard_view, name='dashboard'),
    
    # ==================== BLOG MANAGEMENT (AUTHORS) ====================
    # IMPORTANT: These MUST come BEFORE blog/<slug:slug>/ to avoid conflicts
    path('blog/create/', views.create_blog_view, name='create_blog'),
    path('blog/<int:blog_id>/edit/', views.edit_blog_view, name='edit_blog'),
    path('blog/<int:blog_id>/delete/', views.delete_blog_view, name='delete_blog'),
    path('blog/<int:blog_id>/submit/', views.submit_blog_for_review, name='submit_blog'),
    path('my-blogs/', views.my_blogs_view, name='my_blogs'),
    
    # ==================== CATEGORY MANAGEMENT ====================
    path('categories/', views.manage_categories_view, name='manage_categories'),
    
    # ==================== BLOG DETAIL (PUBLIC) ====================
    # IMPORTANT: This MUST come AFTER blog/create/, blog/<int>/edit/, etc.
    # Otherwise 'create', 'edit', etc. will be treated as blog slugs
    path('blog/<slug:slug>/', views.blog_detail_view, name='blog_detail'),
    
    # NOTE: All moderation features have been moved to Django Admin panel
    # Moderators and admins should use /admin/ to approve/reject blogs and comments
]