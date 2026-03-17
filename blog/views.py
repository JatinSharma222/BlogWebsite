from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .forms import UserRegistrationForm, UserLoginForm, BlogForm, CategoryForm, CommentForm
from .models import Blog, Comment, UserRole, Category, Tag, User
from django.utils.text import slugify
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings


# ==================== AUTHENTICATION VIEWS ====================

def register_view(request):
    """User registration view"""
    
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, 'Registration successful! You can now log in.')
            return redirect('login')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = UserRegistrationForm()
    
    return render(request, 'blog/register.html', {'form': form})


def login_view(request):
    """User login view"""
    
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = UserLoginForm(request, data=request.POST)
        if form.is_valid():
            email = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(request, username=email, password=password)
            
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {user.name}!')
                
                # Redirect to next parameter or dashboard
                next_url = request.GET.get('next', 'dashboard')
                return redirect(next_url)
            else:
                messages.error(request, 'Invalid email or password.')
        else:
            messages.error(request, 'Invalid email or password.')
    else:
        form = UserLoginForm()
    
    return render(request, 'blog/login.html', {'form': form})


@login_required
def logout_view(request):
    """User logout view"""
    
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('login')


def home_view(request):
    """Home page view"""
    
    # If user is logged in, redirect to dashboard
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    return render(request, 'blog/home.html')


# ==================== DASHBOARD VIEWS ====================

@login_required
def dashboard_view(request):
    """User dashboard view - simplified without moderation features"""
    
    user = request.user
    
    # Get user roles
    user_roles = UserRole.objects.filter(user=user).select_related('role')
    roles = [ur.role.name for ur in user_roles]
    
    # Check if user is an author
    is_author = 'Author' in roles or user.is_superuser
    
    # Initialize context
    context = {
        'user': user,
        'roles': roles,
        'is_author': is_author,
    }
    
    # If user is an author, get their blog statistics
    if is_author:
        # Get user's blogs
        user_blogs = Blog.objects.filter(author=user)
        
        # Statistics
        total_blogs = user_blogs.count()
        published_blogs = user_blogs.filter(status='published').count()
        draft_blogs = user_blogs.filter(status='draft').count()
        pending_blogs = user_blogs.filter(status='pending_review').count()
        rejected_blogs = user_blogs.filter(status='rejected').count()
        
        # Get total comments on user's blogs
        total_comments = Comment.objects.filter(blog__author=user).count()
        pending_comments = Comment.objects.filter(blog__author=user, status='pending').count()
        
        # Recent blogs
        recent_blogs = user_blogs.order_by('-created_at')[:5]
        
        context.update({
            'total_blogs': total_blogs,
            'published_blogs': published_blogs,
            'draft_blogs': draft_blogs,
            'pending_blogs': pending_blogs,
            'rejected_blogs': rejected_blogs,
            'total_comments': total_comments,
            'pending_comments': pending_comments,
            'recent_blogs': recent_blogs,
        })
    else:
        # For readers, show categories slider and recent comments
        user_comments = Comment.objects.filter(email=user.email).order_by('-created_at')[:5]
        categories = Category.objects.filter(tenant_id=1).order_by('name')
        context['recent_comments'] = user_comments
        context['categories'] = categories
    
    return render(request, 'blog/dashboard.html', context)


# ==================== BLOG MANAGEMENT VIEWS ====================

@login_required
def create_blog_view(request):
    """Create new blog post"""
    
    # Check if user is an author
    user_roles = UserRole.objects.filter(user=request.user).select_related('role')
    roles = [ur.role.name for ur in user_roles]
    
    if 'Author' not in roles and not request.user.is_superuser:
        messages.error(request, 'Only authors can create blog posts.')
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = BlogForm(request.POST, user=request.user, tenant_id=1)
        if form.is_valid():
            blog = form.save()
            messages.success(request, f'Blog "{blog.title}" created successfully as draft!')
            return redirect('my_blogs')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = BlogForm(user=request.user, tenant_id=1)
    
    return render(request, 'blog/create_blog.html', {'form': form})


@login_required
def edit_blog_view(request, blog_id):
    """Edit existing blog post"""
    
    blog = get_object_or_404(Blog, id=blog_id)
    
    # Check permissions
    if blog.author != request.user and not request.user.can_edit_any_blog():
        messages.error(request, 'You do not have permission to edit this blog.')
        return redirect('my_blogs')
    
    # Check if blog can be edited based on status
    if blog.status in ['pending_review', 'published'] and blog.author == request.user:
        messages.warning(
            request, 
            'This blog is under review or published. Editing will change status to draft and require re-submission.'
        )
    
    if request.method == 'POST':
        form = BlogForm(request.POST, instance=blog, user=request.user, tenant_id=blog.tenant_id)
        if form.is_valid():
            blog = form.save(commit=False)
            
            # If blog was published or pending and is being edited by author, change to draft
            if blog.status in ['pending_review', 'published'] and blog.author == request.user:
                blog.status = 'draft'
                blog.published_at = None
                blog.submitted_at = None
                blog.reviewed_at = None
                blog.reviewed_by = None
                messages.info(request, 'Blog status changed to draft. You need to submit for review again.')
            
            blog.save()
            form.save_m2m()  # Save many-to-many relationships
            messages.success(request, f'Blog "{blog.title}" updated successfully!')
            return redirect('my_blogs')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = BlogForm(instance=blog, user=request.user, tenant_id=blog.tenant_id)
    
    return render(request, 'blog/edit_blog.html', {'form': form, 'blog': blog})


@login_required
def submit_blog_for_review(request, blog_id):
    """Submit a blog for moderation (via admin panel)"""
    
    blog = get_object_or_404(Blog, id=blog_id, author=request.user)
    
    # Check if blog can be submitted
    if blog.status not in ['draft', 'rejected']:
        messages.error(request, 'This blog cannot be submitted for review.')
        return redirect('my_blogs')
    
    if request.method == 'POST':
        blog.status = 'pending_review'
        blog.submitted_at = timezone.now()
        blog.reviewed_at = None
        blog.reviewed_by = None
        blog.rejection_reason = None
        blog.save()
        
        # Send notification to moderators
        send_blog_submission_notification(blog)
        
        messages.success(
            request,
            f'Blog "{blog.title}" has been submitted for review. '
            f'You will be notified via email once it is reviewed by our moderation team.'
        )
        return redirect('my_blogs')
    
    return render(request, 'blog/submit_blog.html', {'blog': blog})


@login_required
def delete_blog_view(request, blog_id):
    """Delete blog post"""
    
    blog = get_object_or_404(Blog, id=blog_id)
    
    # Check permissions
    if blog.author != request.user and not request.user.is_superuser:
        messages.error(request, 'You do not have permission to delete this blog.')
        return redirect('my_blogs')
    
    if request.method == 'POST':
        blog_title = blog.title
        blog.delete()
        messages.success(request, f'Blog "{blog_title}" has been deleted.')
        return redirect('my_blogs')
    
    return render(request, 'blog/delete_blog.html', {'blog': blog})


@login_required
def my_blogs_view(request):
    """List user's blogs"""
    
    # Check if user is an author
    user_roles = UserRole.objects.filter(user=request.user).select_related('role')
    roles = [ur.role.name for ur in user_roles]
    
    if 'Author' not in roles and not request.user.is_superuser:
        messages.error(request, 'Only authors can view this page.')
        return redirect('dashboard')
    
    # Get user's blogs
    blogs = Blog.objects.filter(author=request.user).select_related('category').order_by('-created_at')
    
    context = {
        'blogs': blogs,
    }
    
    return render(request, 'blog/my_blogs.html', context)


# ==================== CATEGORY MANAGEMENT ====================

@login_required
def manage_categories_view(request):
    """Manage blog categories"""
    
    # Check if user is an author
    user_roles = UserRole.objects.filter(user=request.user).select_related('role')
    roles = [ur.role.name for ur in user_roles]
    
    if 'Author' not in roles and not request.user.is_superuser:
        messages.error(request, 'Only authors can manage categories.')
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = CategoryForm(request.POST, tenant_id=1)
        if form.is_valid():
            category = form.save()
            messages.success(request, f'Category "{category.name}" created successfully!')
            return redirect('manage_categories')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = CategoryForm(tenant_id=1)
    
    # Get all categories
    categories = Category.objects.filter(tenant_id=1).order_by('name')
    
    # Get blog count for each category
    for category in categories:
        category.blog_count = Blog.objects.filter(category=category).count()
    
    context = {
        'form': form,
        'categories': categories,
    }
    
    return render(request, 'blog/manage_categories.html', context)


# ==================== PUBLIC VIEWS ====================

def blog_list_view(request):
    """Public blog listing page - shows all published blogs"""
    
    # Get all published blogs
    blogs = Blog.objects.filter(
        tenant_id=1, 
        status='published'
    ).select_related('author', 'category').order_by('-published_at')
    
    # Get all categories for sidebar
    categories = Category.objects.filter(tenant_id=1).order_by('name')
    
    # Get category counts
    for category in categories:
        category.blog_count = Blog.objects.filter(category=category, status='published').count()
    
    context = {
        'blogs': blogs,
        'categories': categories,
    }
    
    return render(request, 'blog/blog_list.html', context)


@login_required
def blog_detail_view(request, slug):
    """Blog detail page - shows full blog content and handles comments"""
    
    # Get the blog by slug, must be published
    blog = get_object_or_404(Blog, slug=slug, tenant_id=1, status='published')
    
    # Get related blogs from same category
    related_blogs = Blog.objects.filter(
        category=blog.category,
        status='published',
        tenant_id=1
    ).exclude(id=blog.id).order_by('-published_at')[:3]
    
    # Get approved comments
    comments = Comment.objects.filter(blog=blog, status='approved').order_by('-created_at')
    total_comments = comments.count()
    
    # Handle comment form submission
    comment_form = CommentForm()
    comment_submitted = False

    if request.method == 'POST':
        comment_form = CommentForm(request.POST)
        if comment_form.is_valid():
            comment = comment_form.save(commit=False)
            comment.blog = blog
            comment.tenant_id = blog.tenant_id
            comment.status = 'pending'
            # Auto-fill name and email from the logged-in user
            comment.name = request.user.name
            comment.email = request.user.email
            comment.save()
            comment_submitted = True
            messages.success(
                request, 
                'Your comment has been submitted and is awaiting moderation. '
                'It will be visible once approved by the blog author or moderators.'
            )
            return redirect('blog_detail', slug=slug)
        else:
            messages.error(request, 'Please correct the errors in your comment.')
    
    context = {
        'blog': blog,
        'related_blogs': related_blogs,
        'comments': comments,
        'total_comments': total_comments,
        'comment_form': comment_form,
        'comment_submitted': comment_submitted,
    }
    
    return render(request, 'blog/blog_detail.html', context)


def category_blogs_view(request, slug):
    """Show all blogs in a specific category"""
    
    # Get the category
    category = get_object_or_404(Category, slug=slug, tenant_id=1)
    
    # Get all published blogs in this category
    blogs = Blog.objects.filter(
        category=category,
        status='published',
        tenant_id=1
    ).select_related('author').order_by('-published_at')
    
    # Get all categories for sidebar
    categories = Category.objects.filter(tenant_id=1).order_by('name')
    
    context = {
        'category': category,
        'blogs': blogs,
        'categories': categories,
    }
    
    return render(request, 'blog/category_blogs.html', context)


# ==================== EMAIL NOTIFICATION HELPERS ====================

def send_blog_submission_notification(blog):
    """Send email to moderators/admins when a blog is submitted"""
    try:
        # Get all superusers and users with can_moderate_blogs permission
        moderators = User.objects.filter(
            userrole__role__name__in=['Moderator', 'Editor']
        ).distinct()
        
        admin_users = User.objects.filter(is_superuser=True)
        
        # Combine and get unique emails
        recipients = list(set(
            list(moderators.values_list('email', flat=True)) + 
            list(admin_users.values_list('email', flat=True))
        ))
        
        if recipients:
            subject = f'📝 New Blog Submission: {blog.title}'
            message = f'''
Hello Moderator,

A new blog has been submitted for review on BlogWebsite:

📰 Title: {blog.title}
✍️  Author: {blog.author.name} ({blog.author.email})
📅 Submitted: {blog.submitted_at.strftime("%B %d, %Y at %I:%M %p")}

Please log in to the Django Admin panel to review and moderate this blog:
{settings.ALLOWED_HOSTS[0] if settings.ALLOWED_HOSTS else 'your-domain.com'}/admin/blog/blog/{blog.id}/change/

---
BlogWebsite Admin System
            '''
            
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                recipients,
                fail_silently=True,
            )
    except Exception as e:
        # Log error but don't break the flow
        print(f"Error sending notification: {e}")