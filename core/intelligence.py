from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone


PROJECT_TASK_TEMPLATES = {
    'Website': [
        ('Discovery and requirements workshop', 'Align goals, pages, stakeholders, and success metrics.'),
        ('Wireframe core pages', 'Prepare homepage, service, and contact page wireframes.'),
        ('Build responsive frontend', 'Implement the approved design across desktop and mobile layouts.'),
        ('QA, browser testing, and launch checklist', 'Validate behavior, polish issues, and prepare release.'),
    ],
    'Mobile App': [
        ('Define MVP feature scope', 'Lock the first release feature set and user flows.'),
        ('Prepare API and data contract', 'Confirm backend endpoints and payload expectations.'),
        ('Implement core screens', 'Build primary mobile screens and shared components.'),
        ('Run device QA and app submission prep', 'Validate on target devices and prepare release checklist.'),
    ],
    'Marketing': [
        ('Campaign objective and audience plan', 'Define goal, target segment, and conversion path.'),
        ('Draft content calendar', 'Outline campaign assets, channels, and publishing dates.'),
        ('Launch creative review', 'Approve copy, design, and tracking setup.'),
        ('Performance reporting setup', 'Prepare KPI dashboard and optimization checkpoints.'),
    ],
    'Design': [
        ('Moodboard and visual direction', 'Establish references, tone, and stylistic goals.'),
        ('Produce first design concepts', 'Create initial design explorations for review.'),
        ('Collect stakeholder feedback', 'Consolidate comments and define revision priorities.'),
        ('Finalize design handoff package', 'Prepare approved assets and developer-ready specs.'),
    ],
    'Consulting': [
        ('Kickoff stakeholder interviews', 'Capture current process, pain points, and objectives.'),
        ('Audit current workflows', 'Review existing operations and identify improvement areas.'),
        ('Prepare recommendations', 'Document strategic actions and quick wins.'),
        ('Present implementation roadmap', 'Align on priorities, ownership, and next steps.'),
    ],
    'General': [
        ('Clarify project scope', 'Confirm goals, deliverables, owners, and timeline.'),
        ('Break work into milestones', 'Create clear execution checkpoints for the team.'),
        ('Track progress review', 'Review progress, blockers, and upcoming deadlines.'),
        ('Delivery and retrospective', 'Close the project and capture learnings.'),
    ],
}


DESCRIPTION_KEYWORD_TASKS = {
    'dashboard': [
        ('Build analytics dashboard modules', 'Create KPI cards, charts, and real-time reporting views.'),
        ('Validate data visualization flows', 'Test accuracy, responsiveness, and state handling for dashboard widgets.'),
    ],
    'analytics': [
        ('Define analytics metrics and KPIs', 'Map success metrics, chart logic, and reporting requirements.'),
        ('Connect analytics data flows', 'Prepare the data pipeline powering dashboards and trend views.'),
    ],
    'ecommerce': [
        ('Design product catalog flow', 'Plan product listings, category browsing, and item detail experience.'),
        ('Build cart and checkout journey', 'Implement cart logic, checkout steps, and order confirmation flow.'),
    ],
    'commerce': [
        ('Design product catalog flow', 'Plan product listings, category browsing, and item detail experience.'),
        ('Build cart and checkout journey', 'Implement cart logic, checkout steps, and order confirmation flow.'),
    ],
    'shop': [
        ('Prepare storefront experience', 'Define shopping journey, merchandising sections, and conversion flow.'),
        ('Test product discovery UX', 'Validate filtering, search, and category browsing.'),
    ],
    'checkout': [
        ('Configure checkout validations', 'Handle cart totals, coupon rules, and checkout error states.'),
        ('Verify order completion flow', 'Test success, failure, and recovery states around checkout.'),
    ],
    'payment': [
        ('Integrate payment workflow', 'Set up checkout, payment states, and transaction tracking.'),
        ('Test billing edge cases', 'Validate failed payments, retries, and confirmation states.'),
    ],
    'chat': [
        ('Implement live messaging flow', 'Build conversation UI, delivery status, and interaction states.'),
        ('Test collaboration notifications', 'Validate mentions, read states, and message alerts.'),
    ],
    'message': [
        ('Model conversation structure', 'Define message threads, participants, and interaction patterns.'),
        ('Refine message interaction states', 'Handle typing, delivery, seen state, and unread behavior.'),
    ],
    'notification': [
        ('Build notification center workflow', 'Support alerts, unread state, and notification actions.'),
        ('Validate alert timing and triggers', 'Test when and how users receive key workflow alerts.'),
    ],
    'auth': [
        ('Set up authentication flow', 'Implement sign-in, sign-up, and guarded access behavior.'),
        ('Review role and permission coverage', 'Verify access rules across sensitive workflows.'),
    ],
    'admin': [
        ('Build admin control workflow', 'Prepare management views, privileged actions, and oversight controls.'),
        ('Test administrative permission paths', 'Validate admin-only actions and sensitive state changes.'),
    ],
    'api': [
        ('Define API integration contract', 'Document payloads, responses, and error states for integrations.'),
        ('Run endpoint integration QA', 'Validate network handling, retries, and fallback behavior.'),
    ],
    'report': [
        ('Prepare reporting logic', 'Map report metrics, export fields, and delivery format.'),
        ('Validate reporting outputs', 'Check calculations and final report presentation.'),
    ],
    'crm': [
        ('Model lead and client lifecycle', 'Define stages, ownership, and record views for CRM workflows.'),
        ('Build account tracking workflow', 'Support client notes, updates, and follow-up states.'),
    ],
    'booking': [
        ('Design booking journey', 'Prepare availability, time-slot selection, and confirmation flow.'),
        ('Test scheduling edge cases', 'Validate rescheduling, cancellation, and time conflict handling.'),
    ],
    'mobile': [
        ('Optimize mobile interaction flow', 'Tune screens, spacing, and touch behavior for mobile users.'),
        ('Run device-specific QA', 'Test layout and feature behavior across target devices.'),
    ],
    'design': [
        ('Refine visual design system', 'Align component styling, states, and interaction language.'),
        ('Collect design review feedback', 'Track revisions from stakeholders and prioritize changes.'),
    ],
    'landing': [
        ('Build conversion-focused landing sections', 'Create hero, trust, CTA, and supporting content sections.'),
        ('Optimize copy and CTA journey', 'Review messaging clarity and conversion path.'),
    ],
}


PROJECT_BLUEPRINTS = {
    'dashboard': [
        ('Planning', 'Map dashboard goals and reporting scope', 'Confirm the decisions this dashboard should support and list required metrics.'),
        ('Data', 'Prepare dashboard data model', 'Define entities, KPI formulas, and how data will feed each widget.'),
        ('Interface', 'Build dashboard widgets and filters', 'Implement cards, charts, filters, and summary panels.'),
        ('Validation', 'Verify reporting accuracy and responsiveness', 'Test calculations, empty states, and responsive behavior.'),
    ],
    'ecommerce': [
        ('Planning', 'Define storefront and conversion flow', 'Map product discovery, cart, checkout, and order confirmation journey.'),
        ('Catalog', 'Build product listing and detail experience', 'Create the browsing, filtering, and product presentation flow.'),
        ('Checkout', 'Implement cart, checkout, and payment states', 'Support cart rules, checkout validation, and payment handling.'),
        ('Validation', 'Run purchase journey QA', 'Test browsing, checkout, failed payment, and confirmation states.'),
    ],
    'chat': [
        ('Planning', 'Map collaboration use cases', 'Define conversation types, users, and notification expectations.'),
        ('Messaging', 'Build messaging and presence workflow', 'Implement conversation UI, delivery states, and presence logic.'),
        ('Notifications', 'Wire notification and unread flows', 'Support mentions, unread counts, and alert timing.'),
        ('Validation', 'Test conversation reliability', 'Validate send, receive, retry, and seen-state behavior.'),
    ],
    'marketing': [
        ('Planning', 'Define campaign and audience strategy', 'Confirm campaign goals, channels, and target personas.'),
        ('Content', 'Build campaign asset workflow', 'Prepare content, visuals, and publishing schedule.'),
        ('Launch', 'Set up campaign execution and tracking', 'Configure rollout, CTA flow, and KPI tracking.'),
        ('Validation', 'Review campaign performance setup', 'Check tracking, reporting, and optimization checkpoints.'),
    ],
    'mobile': [
        ('Planning', 'Define mobile use cases', 'Clarify core screens, gestures, and primary mobile journeys.'),
        ('Experience', 'Build mobile-first screen flow', 'Implement main screens and interaction patterns for mobile use.'),
        ('Optimization', 'Tune responsiveness and device behavior', 'Handle performance, layout, and mobile UX edge cases.'),
        ('Validation', 'Run device QA', 'Verify behavior on target screens and device contexts.'),
    ],
}


@dataclass
class ParsedCommand:
    route_name: str
    params: dict
    label: str


def task_priority_score(task, today=None):
    today = today or timezone.localdate()
    score = 20

    if task.priority == 'High':
        score += 35
    elif task.priority == 'Medium':
        score += 20
    else:
        score += 8

    if task.status == 'Pending':
        score += 18
    elif task.status == 'In Progress':
        score += 12

    if task.deadline:
        days_until = (task.deadline - today).days
        if days_until < 0:
            score += 45
        elif days_until == 0:
            score += 32
        elif days_until <= 3:
            score += 22
        elif days_until <= 7:
            score += 14

    if task.assigned_to is None:
        score += 10

    if task.project.status == 'In Progress':
        score += 8
    elif task.project.status == 'Pending':
        score += 5

    return min(score, 100)


def task_priority_label(score):
    if score >= 80:
        return 'Critical'
    if score >= 60:
        return 'High Focus'
    if score >= 40:
        return 'Watch'
    return 'Stable'


def infer_project_tasks(project_type, description):
    return infer_project_plan('', project_type, description)


def infer_project_plan(name, project_type, description):
    base_templates = list(PROJECT_TASK_TEMPLATES.get(project_type, PROJECT_TASK_TEMPLATES['General']))
    combined_text = f'{name or ""} {description or ""}'.lower()
    keyword_templates = []
    added_titles = set()

    for keyword, blueprint_tasks in PROJECT_BLUEPRINTS.items():
        if keyword in combined_text:
            for phase, title, detail in blueprint_tasks:
                full_title = f'{phase}: {title}'
                if full_title not in added_titles:
                    keyword_templates.append((full_title, detail))
                    added_titles.add(full_title)
            break

    for keyword, keyword_tasks in DESCRIPTION_KEYWORD_TASKS.items():
        if keyword in combined_text:
            for title, detail in keyword_tasks:
                if title not in added_titles:
                    keyword_templates.append((title, detail))
                    added_titles.add(title)

    for title, detail in base_templates:
        if title not in added_titles:
            keyword_templates.append((title, detail))
            added_titles.add(title)

    return keyword_templates[:6]


def project_health(project, today=None):
    today = today or timezone.localdate()
    total_tasks = getattr(project, 'total_tasks', None)
    if total_tasks is None:
        total_tasks = project.tasks.count()
    completed_tasks = getattr(project, 'completed_tasks', None)
    if completed_tasks is None:
        completed_tasks = project.tasks.filter(status='Completed').count()

    overdue_tasks = project.tasks.filter(deadline__lt=today).exclude(status='Completed').count()
    unassigned_high_priority = project.tasks.filter(priority='High', assigned_to__isnull=True).exclude(status='Completed').count()
    completion_ratio = (completed_tasks / total_tasks) if total_tasks else 0

    if overdue_tasks >= 3 or (project.deadline and project.deadline < today and project.status != 'Completed'):
        status = 'Critical'
        summary = f'{overdue_tasks} overdue tasks are putting this timeline at risk.'
    elif overdue_tasks or unassigned_high_priority:
        status = 'Needs Attention'
        if overdue_tasks:
            summary = f'{overdue_tasks} overdue task{"s are" if overdue_tasks != 1 else " is"} slowing this project.'
        else:
            summary = f'{unassigned_high_priority} high-priority task{"s are" if unassigned_high_priority != 1 else " is"} still unassigned.'
    elif completion_ratio >= 0.7 or project.status == 'Completed':
        status = 'Healthy'
        summary = 'Delivery is moving well and milestone completion is strong.'
    else:
        status = 'Steady'
        summary = 'Project is progressing, but it still needs continued execution focus.'

    return {
        'status': status,
        'summary': summary,
        'overdue_tasks': overdue_tasks,
        'completion_ratio': round(completion_ratio * 100),
    }


def executive_briefing(user):
    today = timezone.localdate()
    next_week = today + timedelta(days=7)

    overdue_tasks = user.tasks.filter(deadline__lt=today).exclude(status='Completed').count()
    due_soon_tasks = user.tasks.filter(deadline__range=(today, next_week)).exclude(status='Completed').count()

    overloaded_member = (
        user.__class__.objects.filter(tasks__isnull=False)
        .annotate(open_tasks=Count('tasks', filter=~Q(tasks__status='Completed')))
        .order_by('-open_tasks', 'username')
        .first()
    )

    from .models import Project, Task

    risky_project = (
        Project.objects.annotate(
            overdue_open_tasks=Count('tasks', filter=Q(tasks__deadline__lt=today) & ~Q(tasks__status='Completed'))
        )
        .exclude(status='Completed')
        .order_by('-overdue_open_tasks', 'deadline')
        .first()
    )

    lines = []
    if overdue_tasks:
        lines.append(f'You have {overdue_tasks} overdue task{"s" if overdue_tasks != 1 else ""} to recover.')
    else:
        lines.append('No personal overdue tasks are currently blocking you.')

    if due_soon_tasks:
        lines.append(f'{due_soon_tasks} assigned task{"s are" if due_soon_tasks != 1 else " is"} due within the next 7 days.')

    if overloaded_member and overloaded_member.open_tasks:
        lines.append(f'{overloaded_member.username} is carrying the heaviest open workload right now.')

    if risky_project and risky_project.overdue_open_tasks:
        lines.append(f'{risky_project.name} is the most at-risk project based on overdue work.')

    recommendation = 'Focus first on overdue work, then rebalance assignments on high-priority items.'
    if not overdue_tasks and due_soon_tasks <= 2:
        recommendation = 'Use today to close in-progress tasks and protect upcoming deadlines.'

    return {
        'headline': 'Today\'s AI Brief',
        'lines': lines,
        'recommendation': recommendation,
    }


def build_client_update(project, today=None):
    today = today or timezone.localdate()
    health = project_health(project, today=today)
    next_deadline_task = (
        project.tasks.filter(deadline__isnull=False)
        .exclude(status='Completed')
        .order_by('deadline')
        .first()
    )

    parts = [f'{health["status"]}: {health["summary"]}']
    if next_deadline_task:
        parts.append(f'Next focus is "{next_deadline_task.title}" due {next_deadline_task.deadline:%b %d}.')
    else:
        parts.append('No immediate open deadline is currently pressuring the team.')
    return ' '.join(parts)


def parse_command(query, users):
    text = (query or '').strip().lower()
    if not text:
        return None

    if 'overdue' in text and 'task' in text:
        return ParsedCommand('task_list', {'deadline': 'overdue'}, 'Showing overdue tasks')
    if 'due this week' in text or 'due this week' in text:
        return ParsedCommand('task_list', {'deadline': 'week'}, 'Showing tasks due this week')
    if 'project' in text and 'week' in text:
        return ParsedCommand('project_list', {'deadline': 'week'}, 'Showing projects due this week')
    if 'client' in text:
        client_term = text.replace('clients', '').replace('client', '').strip()
        return ParsedCommand('client_list', {'q': client_term} if client_term else {}, 'Searching client accounts')

    if 'assigned to' in text:
        assignee_name = text.split('assigned to', 1)[1].strip()
        for user in users:
            if assignee_name in user.username.lower() or assignee_name in f'{user.first_name} {user.last_name}'.strip().lower():
                return ParsedCommand('task_list', {'assignee': user.id}, f'Showing tasks assigned to {user.username}')

    if 'project' in text:
        project_term = text.replace('projects', '').replace('project', '').strip()
        return ParsedCommand('project_list', {'q': project_term} if project_term else {}, 'Searching projects')

    if 'task' in text:
        task_term = text.replace('tasks', '').replace('task', '').strip()
        return ParsedCommand('task_list', {'q': task_term} if task_term else {}, 'Searching tasks')

    return None


def assistant_answer(question, stats, upcoming_deadlines, workload_snapshot):
    text = (question or '').strip().lower()
    if not text:
        return None

    if 'focus' in text or 'what should' in text:
        if stats['overdue_tasks']:
            return f'Focus first on the {stats["overdue_tasks"]} overdue tasks, then review work due this week.'
        if stats['due_soon_tasks']:
            return f'No overdue items right now. Prioritize the {stats["due_soon_tasks"]} tasks due within 7 days.'
        return 'The workspace looks stable. Push in-progress tasks toward completion and prepare the next milestone.'

    if 'risk' in text or 'at risk' in text:
        if stats['at_risk_projects']:
            return f'{stats["at_risk_projects"]} project{"s are" if stats["at_risk_projects"] != 1 else " is"} currently at risk. Review overdue tasks and deadline pressure first.'
        return 'No projects are currently flagged as high risk by the dashboard rules.'

    if 'busy' in text or 'workload' in text:
        if workload_snapshot:
            busiest = workload_snapshot[0]
            return f'{busiest.username} currently has the heaviest load with {busiest.open_tasks} open tasks.'
        return 'There is not enough assignment data yet to identify the busiest teammate.'

    if 'deadline' in text or 'due' in text:
        if upcoming_deadlines:
            first = upcoming_deadlines[0]
            return f'The nearest open deadline is "{first.title}" in {first.project.name}, due on {first.deadline:%b %d, %Y}.'
        return 'There are no open upcoming deadlines at the moment.'

    return 'Try asking about focus, risk, workload, or deadlines for a quick executive answer.'
