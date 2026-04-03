from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Client, Project, Task, Notification, ActivityLog

admin.site.register(User, UserAdmin)
admin.site.register(Client)
admin.site.register(Project)
admin.site.register(Task)
admin.site.register(Notification)
admin.site.register(ActivityLog)
