from datetime import timedelta
from urllib.parse import urlencode

from django.db.models import Count, Q
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from django.urls import reverse

from .models import *
from .forms import LoginForm, RegisterForm, ProfileForm, ClientForm, ProjectForm, TaskForm
from .intelligence import (
    PROJECT_TASK_TEMPLATES,
    assistant_answer,
    build_client_update,
    executive_briefing,
    infer_project_plan,
    parse_command,
    project_health,
    task_priority_label,
    task_priority_score,
)


def _is_admin(user):
    return getattr(user, 'role', None) == 'ADMIN'


def _scope_queryset(queryset, user):
    return queryset if _is_admin(user) else queryset.filter(created_by=user)


def _visible_users(user):
    return User.objects.order_by('username') if _is_admin(user) else User.objects.filter(id=user.id).order_by('username')


def _build_url(route_name, params=None):
    base = reverse(route_name)
    if not params:
        return base
    query = urlencode({key: value for key, value in params.items() if value not in ('', None)})
    return f'{base}?{query}' if query else base


def _create_suggested_tasks(project, replace_existing=False):
    templates = infer_project_plan(project.name, project.project_type, project.description)
    if replace_existing:
        project.tasks.filter(is_ai_generated=True).delete()
    elif project.tasks.exists():
        return

    for index, (title, description) in enumerate(templates, start=1):
        Task.objects.create(
            project=project,
            created_by=project.created_by,
            is_ai_generated=True,
            workflow_order=index,
            title=title,
            description=description,
            priority='Medium',
            status='Pending',
        )


def _normalize_task_order(project):
    ai_tasks = list(project.tasks.filter(is_ai_generated=True).order_by('workflow_order', 'created_at', 'id'))
    manual_tasks = list(project.tasks.filter(is_ai_generated=False).order_by('created_at', 'id'))

    order = 1
    for task in ai_tasks + manual_tasks:
        if task.workflow_order != order:
            task.workflow_order = order
            task.save(update_fields=['workflow_order'])
        order += 1


@login_required
def dashboard(request):
    today = timezone.localdate()
    next_week = today + timedelta(days=7)
    clients_qs = _scope_queryset(Client.objects.all(), request.user)
    projects_qs = _scope_queryset(Project.objects.all(), request.user)
    tasks_qs = _scope_queryset(Task.objects.all(), request.user)

    total_tasks = tasks_qs.count()
    completed_tasks = tasks_qs.filter(status='Completed').count()
    pending_tasks = tasks_qs.filter(status='Pending').count()
    in_progress_tasks = tasks_qs.filter(status='In Progress').count()
    overdue_tasks = tasks_qs.filter(
        deadline__lt=today
    ).exclude(status='Completed').count()
    due_soon_tasks = tasks_qs.filter(
        deadline__range=(today, next_week)
    ).exclude(status='Completed').count()
    active_projects = projects_qs.exclude(status='Completed').count()
    total_projects = projects_qs.count()
    completion_rate = round((completed_tasks / total_tasks) * 100) if total_tasks else 0
    at_risk_projects = projects_qs.filter(
        deadline__lt=today
    ).exclude(status='Completed').count()

    stats = {
        'clients_count': clients_qs.count(),
        'projects_count': total_projects,
        'active_projects': active_projects,
        'pending_tasks': pending_tasks,
        'in_progress_tasks': in_progress_tasks,
        'completed_tasks': completed_tasks,
        'overdue_tasks': overdue_tasks,
        'due_soon_tasks': due_soon_tasks,
        'completion_rate': completion_rate,
        'at_risk_projects': at_risk_projects,
    }

    status_breakdown = {
        'Pending': pending_tasks,
        'In Progress': in_progress_tasks,
        'Completed': completed_tasks,
    }

    project_status_breakdown = {
        'pending': projects_qs.filter(status='Pending').count(),
        'in_progress': projects_qs.filter(status='In Progress').count(),
        'completed': projects_qs.filter(status='Completed').count(),
    }

    upcoming_deadlines = _scope_queryset(Task.objects.select_related('project', 'assigned_to'), request.user).filter(
        deadline__isnull=False
    ).exclude(status='Completed').order_by('deadline')[:6]

    visible_task_filter = Q(tasks__isnull=False)
    if not _is_admin(request.user):
        visible_task_filter &= Q(tasks__created_by=request.user)

    workload_snapshot = (
        User.objects.filter(visible_task_filter)
        .annotate(
            total_tasks=Count('tasks', filter=Q(tasks__created_by=request.user) if not _is_admin(request.user) else Q()),
            open_tasks=Count('tasks', filter=(~Q(tasks__status='Completed') & Q(tasks__created_by=request.user)) if not _is_admin(request.user) else ~Q(tasks__status='Completed')),
            overdue_tasks=Count(
                'tasks',
                filter=(Q(tasks__deadline__lt=today) & ~Q(tasks__status='Completed') & Q(tasks__created_by=request.user)) if not _is_admin(request.user) else (Q(tasks__deadline__lt=today) & ~Q(tasks__status='Completed'))
            ),
        )
        .order_by('-open_tasks', 'username')[:5]
    )

    recent_activities = ActivityLog.objects.order_by('-timestamp')[:5] if _is_admin(request.user) else ActivityLog.objects.filter(user=request.user).order_by('-timestamp')[:5]
    briefing = executive_briefing(request.user)
    assistant_prompt = request.GET.get('ask', '').strip()
    assistant_response = assistant_answer(assistant_prompt, stats, list(upcoming_deadlines), list(workload_snapshot))

    return render(request, 'dashboard.html', {
        'stats': stats,
        'status_breakdown': status_breakdown,
        'project_status_breakdown': project_status_breakdown,
        'upcoming_deadlines': upcoming_deadlines,
        'workload_snapshot': workload_snapshot,
        'recent_activities': recent_activities,
        'today': today,
        'briefing': briefing,
        'assistant_prompt': assistant_prompt,
        'assistant_response': assistant_response,
    })

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username').strip()
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is None and '@' in username:
                matched_user = get_user_model().objects.filter(email__iexact=username).first()
                if matched_user:
                    user = authenticate(username=matched_user.username, password=password)
            if user is not None:
                login(request, user)
                ActivityLog.objects.create(user=user, action_description="Logged in")
                return redirect('dashboard')
            else:
                messages.error(request, 'Invalid username or password.')
    else:
        form = LoginForm()
    return render(request, 'registration/login.html', {'form': form})

def logout_view(request):
    if request.user.is_authenticated:
        ActivityLog.objects.create(user=request.user, action_description="Logged out")
    logout(request)
    return redirect('login')

def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            ActivityLog.objects.create(user=user, action_description="Registered new account")
            return redirect('dashboard')
    else:
        form = RegisterForm()
    return render(request, 'registration/register.html', {'form': form})


@login_required
def profile_view(request):
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            ActivityLog.objects.create(user=request.user, action_description="Updated profile")
            messages.success(request, "Profile updated successfully.")
            return redirect('profile')
    else:
        form = ProfileForm(instance=request.user)

    assigned_tasks = Task.objects.filter(assigned_to=request.user).count()
    completed_tasks = Task.objects.filter(assigned_to=request.user, status='Completed').count()
    active_projects = Project.objects.filter(tasks__assigned_to=request.user).distinct().count()

    return render(request, 'core/profile.html', {
        'form': form,
        'profile_stats': {
            'assigned_tasks': assigned_tasks,
            'completed_tasks': completed_tasks,
            'active_projects': active_projects,
        }
    })

@login_required
def client_list(request):
    query = request.GET.get('q', '').strip()
    sort = request.GET.get('sort', 'newest')
    parsed_command = parse_command(query, _visible_users(request.user))
    if parsed_command and parsed_command.route_name != 'client_list':
        return redirect(_build_url(parsed_command.route_name, parsed_command.params))

    clients = _scope_queryset(Client.objects.all(), request.user)
    if query:
        clients = clients.filter(
            Q(name__icontains=query) |
            Q(email__icontains=query) |
            Q(company__icontains=query) |
            Q(phone__icontains=query)
        )

    sort_map = {
        'newest': '-created_at',
        'oldest': 'created_at',
        'name': 'name',
        'company': 'company',
    }
    clients = clients.order_by(sort_map.get(sort, '-created_at'))

    return render(request, 'core/client_list.html', {
        'clients': clients,
        'filters': {
            'q': query,
            'sort': sort,
        },
        'search_hint': parsed_command.label if parsed_command else None,
        'clients_count': clients.count(),
        'clear_filters_url': request.path,
    })

@login_required
def client_create(request):
    if request.method == 'POST':
        form = ClientForm(request.POST)
        if form.is_valid():
            client = form.save(commit=False)
            client.created_by = request.user
            client.save()
            ActivityLog.objects.create(user=request.user, action_description=f"Created client {client.name}")
            messages.success(request, "Client created successfully!")
            return redirect('client_list')
    else:
        form = ClientForm()
    return render(request, 'core/client_form.html', {'form': form})

@login_required
def project_list(request):
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    priority = request.GET.get('priority', '').strip()
    deadline = request.GET.get('deadline', '').strip()
    sort = request.GET.get('sort', 'newest')
    today = timezone.localdate()
    next_week = today + timedelta(days=7)
    parsed_command = parse_command(query, _visible_users(request.user))
    if parsed_command and parsed_command.route_name != 'project_list':
        return redirect(_build_url(parsed_command.route_name, parsed_command.params))

    projects = _scope_queryset(Project.objects.select_related('client'), request.user).annotate(
        total_tasks=Count('tasks'),
        completed_tasks=Count('tasks', filter=Q(tasks__status='Completed')),
    )
    if query:
        projects = projects.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query) |
            Q(client__name__icontains=query)
        )
    if status:
        projects = projects.filter(status=status)
    if priority:
        projects = projects.filter(priority=priority)
    if deadline == 'overdue':
        projects = projects.filter(deadline__lt=today).exclude(status='Completed')
    elif deadline == 'week':
        projects = projects.filter(deadline__range=(today, next_week)).exclude(status='Completed')
    elif deadline == 'none':
        projects = projects.filter(deadline__isnull=True)

    sort_map = {
        'newest': '-created_at',
        'oldest': 'created_at',
        'deadline': 'deadline',
        'priority': 'priority',
        'name': 'name',
    }
    projects = projects.order_by(sort_map.get(sort, '-created_at'))
    for project in projects:
        project.health = project_health(project, today=today)
        project.client_update = build_client_update(project, today=today)

    return render(request, 'core/project_list.html', {
        'projects': projects,
        'filters': {
            'q': query,
            'status': status,
            'priority': priority,
            'deadline': deadline,
            'sort': sort,
        },
        'search_hint': parsed_command.label if parsed_command else None,
        'status_choices': Project.STATUS_CHOICES,
        'priority_choices': Project.PRIORITY_CHOICES,
        'project_type_choices': Project.PROJECT_TYPE_CHOICES,
        'projects_count': projects.count(),
        'clear_filters_url': request.path,
    })

@login_required
def project_create(request):
    if request.method == 'POST':
        form = ProjectForm(request.POST, user=request.user)
        if form.is_valid():
            project = form.save(commit=False)
            project.created_by = request.user
            project.save()
            generate_ai_tasks = request.POST.get('generate_ai_tasks') == '1'
            if generate_ai_tasks:
                _create_suggested_tasks(project)
            ActivityLog.objects.create(user=request.user, action_description=f"Created project {project.name}")
            if generate_ai_tasks:
                messages.success(request, "Project created successfully with AI starter tasks.")
            else:
                messages.success(request, "Project created successfully. You can add tasks manually or generate AI tasks later.")
            return redirect('project_list')
    else:
        form = ProjectForm(user=request.user)
    return render(request, 'core/project_form.html', {'form': form})

@login_required
def task_list(request):
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    priority = request.GET.get('priority', '').strip()
    assignee = request.GET.get('assignee', '').strip()
    project = request.GET.get('project', '').strip()
    deadline = request.GET.get('deadline', '').strip()
    sort = request.GET.get('sort', 'newest')
    today = timezone.localdate()
    next_week = today + timedelta(days=7)
    parsed_command = parse_command(query, _visible_users(request.user))
    if parsed_command and parsed_command.route_name != 'task_list':
        return redirect(_build_url(parsed_command.route_name, parsed_command.params))

    tasks = _scope_queryset(Task.objects.select_related('project', 'assigned_to', 'project__client'), request.user)
    if query:
        tasks = tasks.filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(project__name__icontains=query) |
            Q(project__client__name__icontains=query) |
            Q(assigned_to__username__icontains=query)
        )
    if status:
        tasks = tasks.filter(status=status)
    if priority:
        tasks = tasks.filter(priority=priority)
    if assignee:
        tasks = tasks.filter(assigned_to_id=assignee)
    if project:
        tasks = tasks.filter(project_id=project)
    if deadline == 'overdue':
        tasks = tasks.filter(deadline__lt=today).exclude(status='Completed')
    elif deadline == 'today':
        tasks = tasks.filter(deadline=today).exclude(status='Completed')
    elif deadline == 'week':
        tasks = tasks.filter(deadline__range=(today, next_week)).exclude(status='Completed')
    elif deadline == 'none':
        tasks = tasks.filter(deadline__isnull=True)

    sort_map = {
        'newest': '-created_at',
        'oldest': 'created_at',
        'deadline': 'deadline',
        'priority': 'priority',
        'status': 'status',
        'title': 'title',
    }
    if sort in ('newest', 'oldest'):
        tasks = tasks.order_by('project__client__name', 'project__name', 'workflow_order', 'created_at')
    else:
        tasks = tasks.order_by(sort_map.get(sort, 'workflow_order'))
    prioritized_tasks = []
    for task in tasks:
        task.ai_priority_score = task_priority_score(task, today=today)
        task.ai_priority_label = task_priority_label(task.ai_priority_score)
        prioritized_tasks.append(task)

    if sort == 'smart':
        prioritized_tasks = sorted(prioritized_tasks, key=lambda item: (-item.ai_priority_score, item.deadline is None, item.deadline or today))

    project_task_groups = []
    grouped_projects = _scope_queryset(
        Project.objects.select_related('client').annotate(
            total_tasks=Count('tasks'),
            completed_tasks=Count('tasks', filter=Q(tasks__status='Completed')),
        ),
        request.user,
    ).order_by('client__name', 'name')

    task_map = {}
    for task in prioritized_tasks:
        task_map.setdefault(task.project_id, []).append(task)

    for project_item in grouped_projects:
        grouped = task_map.get(project_item.id, [])
        if not grouped and project:
            continue
        project_item.health = project_health(project_item, today=today)
        project_task_groups.append({
            'project': project_item,
            'tasks': grouped,
            'open_count': len([item for item in grouped if item.status != 'Completed']),
        })

    return render(request, 'core/task_list.html', {
        'tasks': prioritized_tasks,
        'project_task_groups': project_task_groups,
        'filters': {
            'q': query,
            'status': status,
            'priority': priority,
            'assignee': assignee,
            'project': project,
            'deadline': deadline,
            'sort': sort,
        },
        'search_hint': parsed_command.label if parsed_command else None,
        'status_choices': Task.STATUS_CHOICES,
        'priority_choices': Task.PRIORITY_CHOICES,
        'assignees': _visible_users(request.user),
        'projects': _scope_queryset(Project.objects.order_by('name'), request.user),
        'tasks_count': tasks.count(),
        'clear_filters_url': request.path,
    })

@login_required
def task_create(request):
    if request.method == 'POST':
        form = TaskForm(request.POST, user=request.user)
        if form.is_valid():
            task = form.save(commit=False)
            task.created_by = request.user
            task.workflow_order = task.project.tasks.count() + 1
            task.save()
            _normalize_task_order(task.project)
            ActivityLog.objects.create(user=request.user, action_description=f"Created task {task.title}")
            messages.success(request, "Task created successfully!")
            return redirect('task_list')
    else:
        form = TaskForm(user=request.user)
    return render(request, 'core/task_form.html', {'form': form})

@login_required
def update_task_status(request, task_id):
    if request.method == 'POST':
        import json
        try:
            data = json.loads(request.body)
            new_status = data.get('status')
            task = get_object_or_404(_scope_queryset(Task.objects.all(), request.user), id=task_id)
            if new_status in dict(Task.STATUS_CHOICES):
                task.status = new_status
                task.save()
                ActivityLog.objects.create(user=request.user, action_description=f"Updated task '{task.title}' to {new_status}")
                return JsonResponse({'status': 'ok'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Invalid request method'}, status=405)

@login_required
def get_notifications(request):
    today = timezone.localdate()
    next_week = today + timedelta(days=7)

    stored = list(
        Notification.objects.filter(user=request.user, is_read=False)
        .order_by('-created_at')
        .values('id', 'message', 'created_at')[:5]
    )

    smart_notifications = []
    overdue_count = Task.objects.filter(
        assigned_to=request.user,
        deadline__lt=today,
    ).exclude(status='Completed').count()
    due_soon_count = Task.objects.filter(
        assigned_to=request.user,
        deadline__range=(today, next_week),
    ).exclude(status='Completed').count()
    visible_tasks = _scope_queryset(Task.objects.all(), request.user)
    unassigned_high_priority = visible_tasks.filter(
        priority='High',
        assigned_to__isnull=True,
    ).exclude(status='Completed').count()

    if overdue_count:
        smart_notifications.append({
            'id': 'smart-overdue',
            'message': f'You have {overdue_count} overdue task{"s" if overdue_count != 1 else ""} that need attention.',
            'created_at': str(today),
        })
    if due_soon_count:
        smart_notifications.append({
            'id': 'smart-due-soon',
            'message': f'{due_soon_count} of your task{"s are" if due_soon_count != 1 else " is"} due within the next 7 days.',
            'created_at': str(today),
        })
    if unassigned_high_priority:
        smart_notifications.append({
            'id': 'smart-unassigned',
            'message': f'{unassigned_high_priority} high-priority task{"s are" if unassigned_high_priority != 1 else " is"} still unassigned.',
            'created_at': str(today),
        })

    return JsonResponse({'notifications': smart_notifications + stored})

@login_required
def client_update(request, pk):
    client = get_object_or_404(_scope_queryset(Client.objects.all(), request.user), pk=pk)
    if request.method == 'POST':
        form = ClientForm(request.POST, instance=client)
        if form.is_valid():
            form.save()
            ActivityLog.objects.create(user=request.user, action_description=f"Updated client {client.name}")
            messages.success(request, "Client updated successfully!")
            return redirect('client_list')
    else:
        form = ClientForm(instance=client)
    return render(request, 'core/client_form.html', {'form': form, 'is_update': True, 'client': client})

@login_required
def client_delete(request, pk):
    client = get_object_or_404(_scope_queryset(Client.objects.all(), request.user), pk=pk)
    if request.method == 'POST':
        name = client.name
        client.delete()
        ActivityLog.objects.create(user=request.user, action_description=f"Deleted client {name}")
        messages.success(request, "Client deleted successfully!")
        return redirect('client_list')
    return render(request, 'core/confirm_delete.html', {'object': client, 'type': 'Client', 'cancel_url': 'client_list'})

@login_required
def project_update(request, pk):
    project = get_object_or_404(_scope_queryset(Project.objects.all(), request.user), pk=pk)
    if request.method == 'POST':
        form = ProjectForm(request.POST, instance=project, user=request.user)
        if form.is_valid():
            original_name = project.name
            original_type = project.project_type
            original_description = project.description
            project = form.save()
            details_changed = (
                project.name != original_name or
                project.project_type != original_type or
                project.description != original_description
            )
            should_regenerate = request.POST.get('regenerate_ai_tasks') == '1' or details_changed
            if should_regenerate:
                _create_suggested_tasks(project, replace_existing=True)
            _normalize_task_order(project)
            ActivityLog.objects.create(user=request.user, action_description=f"Updated project {project.name}")
            if should_regenerate:
                messages.success(request, "Project updated and AI-generated tasks refreshed from the latest project details.")
            else:
                messages.success(request, "Project updated successfully!")
            return redirect('project_list')
    else:
        form = ProjectForm(instance=project, user=request.user)
    return render(request, 'core/project_form.html', {'form': form, 'is_update': True, 'project': project})

@login_required
def project_delete(request, pk):
    project = get_object_or_404(_scope_queryset(Project.objects.all(), request.user), pk=pk)
    if request.method == 'POST':
        name = project.name
        project.delete()
        ActivityLog.objects.create(user=request.user, action_description=f"Deleted project {name}")
        messages.success(request, "Project deleted successfully!")
        return redirect('project_list')
    return render(request, 'core/confirm_delete.html', {'object': project, 'type': 'Project', 'cancel_url': 'project_list'})

@login_required
def task_update(request, pk):
    task = get_object_or_404(_scope_queryset(Task.objects.all(), request.user), pk=pk)
    if request.method == 'POST':
        form = TaskForm(request.POST, instance=task, user=request.user)
        if form.is_valid():
            original_project = task.project
            updated_task = form.save(commit=False)
            if updated_task.project_id != original_project.id:
                updated_task.workflow_order = updated_task.project.tasks.count() + 1
            updated_task.save()
            _normalize_task_order(original_project)
            _normalize_task_order(updated_task.project)
            ActivityLog.objects.create(user=request.user, action_description=f"Updated task {task.title}")
            messages.success(request, "Task updated successfully!")
            return redirect('task_list')
    else:
        form = TaskForm(instance=task, user=request.user)
    return render(request, 'core/task_form.html', {'form': form, 'is_update': True, 'task': task})

@login_required
def task_delete(request, pk):
    task = get_object_or_404(_scope_queryset(Task.objects.all(), request.user), pk=pk)
    if request.method == 'POST':
        title = task.title
        project = task.project
        task.delete()
        _normalize_task_order(project)
        ActivityLog.objects.create(user=request.user, action_description=f"Deleted task {title}")
        messages.success(request, "Task deleted successfully!")
        return redirect('task_list')
    return render(request, 'core/confirm_delete.html', {'object': task, 'type': 'Task', 'cancel_url': 'task_list'})
