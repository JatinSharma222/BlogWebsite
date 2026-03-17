from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html
from django.urls import reverse
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from .models import User, Role, Permission, RolePermission, UserRole, Category, Tag, Blog, Comment


class UserRoleInline(admin.TabularInline):
    """Inline for managing user roles"""
    model = UserRole
    extra = 1
    verbose_name = "Role"
    verbose_name_plural = "Roles"


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Custom User Admin with RBAC support"""
    
    list_display = ('email', 'name', 'display_roles', 'is_active', 'is_staff', 'is_superuser', 'created_at')
    list_filter = ('is_active', 'is_staff', 'is_superuser', 'created_at', 'userrole__role__name')
    search_fields = ('name', 'email')
    readonly_fields = ('created_at', 'last_login')
    ordering = ('-created_at',)
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('email', 'name', 'password')
        }),
        ('Permissions & Access', {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')
        }),
        ('Important Dates', {
            'fields': ('last_login', 'created_at'),
            'classes': ('collapse',)
        }),
    )
    
    add_fieldsets = (
        ('Create New User', {
            'classes': ('wide',),
            'fields': ('email', 'name', 'password1', 'password2', 'is_staff', 'is_active'),
        }),
    )
    
    inlines = [UserRoleInline]
    
    def display_roles(self, obj):
        """Display all roles for this user with colored badges"""
        roles = obj.get_roles()
        if not roles:
            return format_html('<span style="color: #999;">No roles</span>')
        
        badges = []
        color_map = {
            'Author': '#28a745',
            'Reader': '#6c757d',
            'Moderator': '#ffc107',
            'Editor': '#007bff',
        }
        
        for role in roles:
            color = color_map.get(role, '#6c757d')
            badges.append(
                f'<span style="background-color: {color}; color: white; '
                f'padding: 3px 8px; border-radius: 3px; margin-right: 4px; '
                f'font-size: 11px;">{role}</span>'
            )
        
        return format_html(''.join(badges))
    
    display_roles.short_description = 'Roles'


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    """Role Admin"""
    
    list_display = ('name', 'user_count', 'permission_count')
    search_fields = ('name',)
    
    def user_count(self, obj):
        """Count users with this role"""
        count = UserRole.objects.filter(role=obj).count()
        return format_html(
            '<span style="background-color: #007bff; color: white; '
            'padding: 2px 6px; border-radius: 3px;">{}</span>',
            count
        )
    user_count.short_description = 'Users'
    
    def permission_count(self, obj):
        """Count permissions for this role"""
        count = RolePermission.objects.filter(role=obj).count()
        return count
    permission_count.short_description = 'Permissions'


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    """Permission Admin"""
    
    list_display = ('name', 'role_count')
    search_fields = ('name',)
    
    def role_count(self, obj):
        """Count roles with this permission"""
        return RolePermission.objects.filter(permission=obj).count()
    role_count.short_description = 'Roles'


@admin.register(RolePermission)
class RolePermissionAdmin(admin.ModelAdmin):
    """Role Permission mapping Admin"""
    
    list_display = ('role', 'permission')
    list_filter = ('role',)
    search_fields = ('role__name', 'permission__name')


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    """User Role mapping Admin"""
    
    list_display = ('user', 'user_email', 'role', 'assigned_date')
    list_filter = ('role',)
    search_fields = ('user__name', 'user__email', 'role__name')
    
    def user_email(self, obj):
        return obj.user.email
    user_email.short_description = 'Email'
    
    def assigned_date(self, obj):
        """Show when role was assigned (approximation)"""
        return obj.user.created_at
    assigned_date.short_description = 'User Created'


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    """Category Admin"""
    
    list_display = ('name', 'slug', 'tenant_id', 'blog_count', 'published_blogs')
    list_filter = ('tenant_id',)
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}
    
    def blog_count(self, obj):
        """Total blogs in this category"""
        count = Blog.objects.filter(category=obj).count()
        return format_html(
            '<span style="color: #007bff; font-weight: bold;">{}</span>',
            count
        )
    blog_count.short_description = 'Total Blogs'
    
    def published_blogs(self, obj):
        """Published blogs count"""
        count = Blog.objects.filter(category=obj, status='published').count()
        return format_html(
            '<span style="background-color: #28a745; color: white; '
            'padding: 2px 6px; border-radius: 3px;">{} published</span>',
            count
        )
    published_blogs.short_description = 'Published'


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    """Tag Admin"""
    
    list_display = ('name', 'slug', 'tenant_id')
    list_filter = ('tenant_id',)
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Blog)
class BlogAdmin(admin.ModelAdmin):
    """Enhanced Blog Admin with moderation capabilities"""
    
    list_display = (
        'title_with_status',
        'author',
        'category',
        'status_badge',
        'submitted_at',
        'reviewed_by',
        'published_at',
        'created_at'
    )
    
    list_filter = (
        'status',
        'created_at',
        'submitted_at',
        'reviewed_at',
        'published_at',
        'category',
        'author'
    )
    
    search_fields = ('title', 'excerpt', 'content', 'author__name', 'author__email')
    prepopulated_fields = {'slug': ('title',)}
    readonly_fields = ('created_at', 'updated_at', 'submitted_at', 'reviewed_at', 'published_at')
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('tenant_id', 'title', 'slug', 'excerpt', 'content', 'featured_image')
        }),
        ('Publishing', {
            'fields': ('status', 'author', 'category')
        }),
        ('Moderation', {
            'fields': ('submitted_at', 'reviewed_at', 'reviewed_by', 'rejection_reason'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'published_at'),
            'classes': ('collapse',)
        }),
    )
    
    actions = [
        'approve_and_publish_blogs',
        'reject_blogs_action',
        'mark_as_draft',
        'archive_blogs'
    ]
    
    def title_with_status(self, obj):
        """Display title with clickable link"""
        url = reverse('admin:blog_blog_change', args=[obj.pk])
        return format_html(
            '<a href="{}" style="font-weight: bold; text-decoration: none;">{}</a>',
            url,
            obj.title[:60] + '...' if len(obj.title) > 60 else obj.title
        )
    title_with_status.short_description = 'Title'
    
    def status_badge(self, obj):
        """Display status as colored badge"""
        status_colors = {
            'draft': '#6c757d',
            'pending_review': '#ffc107',
            'published': '#28a745',
            'rejected': '#dc3545',
            'archived': '#17a2b8',
        }
        
        color = status_colors.get(obj.status, '#6c757d')
        return format_html(
            '<span style="background-color: {}; color: white; '
            'padding: 4px 10px; border-radius: 12px; font-size: 11px; '
            'font-weight: bold; text-transform: uppercase;">{}</span>',
            color,
            obj.get_status_display()
        )
    status_badge.short_description = 'Status'
    
    def approve_and_publish_blogs(self, request, queryset):
        """Bulk approve and publish blogs"""
        pending_blogs = queryset.filter(status='pending_review')
        
        if not pending_blogs.exists():
            self.message_user(request, 'No pending blogs to approve.', level='warning')
            return
        
        updated_count = 0
        for blog in pending_blogs:
            blog.status = 'published'
            blog.reviewed_at = timezone.now()
            blog.reviewed_by = request.user
            blog.published_at = timezone.now()
            blog.rejection_reason = None
            blog.save()
            
            # Send approval email
            self._send_approval_email(blog)
            updated_count += 1
        
        self.message_user(
            request,
            f'{updated_count} blog(s) approved and published successfully! ✅',
            level='success'
        )
    
    approve_and_publish_blogs.short_description = '✅ Approve & Publish selected blogs'
    
    def reject_blogs_action(self, request, queryset):
        """Bulk reject blogs (requires rejection reason via admin form)"""
        pending_blogs = queryset.filter(status='pending_review')
        
        if not pending_blogs.exists():
            self.message_user(request, 'No pending blogs to reject.', level='warning')
            return
        
        # For bulk rejection, we'll mark as rejected with a generic reason
        # Moderators should individually reject for specific feedback
        updated_count = 0
        for blog in pending_blogs:
            blog.status = 'rejected'
            blog.reviewed_at = timezone.now()
            blog.reviewed_by = request.user
            
            if not blog.rejection_reason:
                blog.rejection_reason = 'This blog needs revision. Please review and resubmit with improvements.'
            
            blog.save()
            
            # Send rejection email
            self._send_rejection_email(blog)
            updated_count += 1
        
        self.message_user(
            request,
            f'{updated_count} blog(s) rejected. Authors have been notified. ⚠️',
            level='warning'
        )
    
    reject_blogs_action.short_description = '❌ Reject selected blogs'
    
    def mark_as_draft(self, request, queryset):
        """Mark blogs as draft"""
        updated = queryset.update(
            status='draft',
            published_at=None,
            submitted_at=None,
            reviewed_at=None,
            reviewed_by=None,
            rejection_reason=None
        )
        self.message_user(request, f'{updated} blog(s) marked as draft. 📝')
    
    mark_as_draft.short_description = '📝 Mark as Draft'
    
    def archive_blogs(self, request, queryset):
        """Archive published blogs"""
        updated = queryset.filter(status='published').update(status='archived')
        self.message_user(request, f'{updated} blog(s) archived. 📦')
    
    archive_blogs.short_description = '📦 Archive selected blogs'
    
    def _send_approval_email(self, blog):
        """Send approval notification to author"""
        try:
            subject = f'✅ Your Blog "{blog.title}" has been Approved!'
            message = f'''
Congratulations! 🎉

Your blog "{blog.title}" has been approved and is now live on the website.

📅 Approved on: {blog.reviewed_at.strftime("%B %d, %Y at %I:%M %p")}
👤 Approved by: {blog.reviewed_by.name if blog.reviewed_by else 'Admin'}

Your blog is now visible to all readers. Keep up the great work!

---
BlogWebsite Team
            '''
            
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                [blog.author.email],
                fail_silently=True,
            )
        except Exception as e:
            print(f"Error sending approval email: {e}")
    
    def _send_rejection_email(self, blog):
        """Send rejection notification to author"""
        try:
            subject = f'📝 Your Blog "{blog.title}" Needs Revision'
            message = f'''
Hello {blog.author.name},

Your blog "{blog.title}" has been reviewed and requires some changes before it can be published.

Feedback from moderator:
{blog.rejection_reason}

📅 Reviewed on: {blog.reviewed_at.strftime("%B %d, %Y at %I:%M %p")}
👤 Reviewed by: {blog.reviewed_by.name if blog.reviewed_by else 'Admin'}

Please make the necessary improvements and submit again. Your blog has been set to "Rejected" status, 
so you can edit and resubmit it.

---
BlogWebsite Team
            '''
            
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                [blog.author.email],
                fail_silently=True,
            )
        except Exception as e:
            print(f"Error sending rejection email: {e}")
    
    def save_model(self, request, obj, form, change):
        """Override save to track reviewer and send notifications"""
        
        # Track status changes
        old_status = None
        if change:
            old_obj = Blog.objects.get(pk=obj.pk)
            old_status = old_obj.status
        
        # If status changed to published or rejected, set reviewer
        if old_status != obj.status:
            if obj.status == 'published':
                obj.reviewed_at = timezone.now()
                obj.reviewed_by = request.user
                if not obj.published_at:
                    obj.published_at = timezone.now()
            elif obj.status == 'rejected':
                obj.reviewed_at = timezone.now()
                obj.reviewed_by = request.user
        
        super().save_model(request, obj, form, change)
        
        # Send notifications
        if change and old_status != obj.status:
            if obj.status == 'published':
                self._send_approval_email(obj)
            elif obj.status == 'rejected':
                self._send_rejection_email(obj)
    
    def get_queryset(self, request):
        """Filter blogs based on user permissions"""
        qs = super().get_queryset(request)
        
        # Superusers and staff with moderate_blogs permission see all
        if request.user.is_superuser or request.user.has_perm('blog.can_moderate_blogs'):
            return qs
        
        # Authors only see their own blogs
        if request.user.has_role('Author'):
            return qs.filter(author=request.user)
        
        # Others see nothing
        return qs.none()


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    """Enhanced Comment Admin with moderation capabilities"""
    
    list_display = (
        'comment_preview',
        'name',
        'email',
        'blog_title',
        'status_badge',
        'reviewed_by',
        'created_at'
    )
    
    list_filter = ('status', 'created_at', 'reviewed_at')
    search_fields = ('name', 'email', 'comment', 'blog__title')
    readonly_fields = ('created_at', 'reviewed_at')
    
    fieldsets = (
        ('Comment Information', {
            'fields': ('tenant_id', 'blog', 'name', 'email', 'comment')
        }),
        ('Moderation', {
            'fields': ('status', 'reviewed_at', 'reviewed_by')
        }),
        ('Timestamp', {
            'fields': ('created_at',)
        }),
    )
    
    actions = [
        'approve_comments',
        'reject_comments',
        'mark_as_spam'
    ]
    
    def comment_preview(self, obj):
        """Show comment preview"""
        preview = obj.comment[:60] + '...' if len(obj.comment) > 60 else obj.comment
        return format_html('<em>{}</em>', preview)
    comment_preview.short_description = 'Comment'
    
    def blog_title(self, obj):
        """Show blog title as link"""
        url = reverse('admin:blog_blog_change', args=[obj.blog.pk])
        return format_html(
            '<a href="{}">{}</a>',
            url,
            obj.blog.title[:40] + '...' if len(obj.blog.title) > 40 else obj.blog.title
        )
    blog_title.short_description = 'Blog'
    
    def status_badge(self, obj):
        """Display status as colored badge"""
        status_colors = {
            'pending': '#ffc107',
            'approved': '#28a745',
            'rejected': '#dc3545',
            'spam': '#6c757d',
        }
        
        color = status_colors.get(obj.status, '#6c757d')
        return format_html(
            '<span style="background-color: {}; color: white; '
            'padding: 4px 10px; border-radius: 12px; font-size: 11px; '
            'font-weight: bold;">{}</span>',
            color,
            obj.get_status_display().upper()
        )
    status_badge.short_description = 'Status'
    
    def approve_comments(self, request, queryset):
        """Bulk approve comments"""
        updated = queryset.filter(status='pending').update(
            status='approved',
            reviewed_at=timezone.now(),
            reviewed_by=request.user
        )
        self.message_user(request, f'{updated} comment(s) approved. ✅', level='success')
    approve_comments.short_description = '✅ Approve selected comments'
    
    def reject_comments(self, request, queryset):
        """Bulk reject comments"""
        updated = queryset.filter(status='pending').update(
            status='rejected',
            reviewed_at=timezone.now(),
            reviewed_by=request.user
        )
        self.message_user(request, f'{updated} comment(s) rejected. ❌', level='warning')
    reject_comments.short_description = '❌ Reject selected comments'
    
    def mark_as_spam(self, request, queryset):
        """Mark comments as spam"""
        updated = queryset.update(
            status='spam',
            reviewed_at=timezone.now(),
            reviewed_by=request.user
        )
        self.message_user(request, f'{updated} comment(s) marked as spam. 🚫', level='warning')
    mark_as_spam.short_description = '🚫 Mark as spam'
    
    def get_queryset(self, request):
        """Filter comments based on user permissions"""
        qs = super().get_queryset(request)
        
        # Superusers and moderators see all
        if request.user.is_superuser or request.user.has_perm('blog.can_moderate_comments'):
            return qs
        
        # Authors see comments on their own blogs
        if request.user.has_role('Author'):
            return qs.filter(blog__author=request.user)
        
        # Others see nothing
        return qs.none()


# Customize Admin Site
admin.site.site_header = "BlogWebsite Admin"
admin.site.site_title = "BlogWebsite Admin Portal"
admin.site.index_title = "Welcome to BlogWebsite Administration"