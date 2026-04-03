from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import ActivityLog, Client, Project, Task, User


class AuthenticatedViewTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='owner',
            password='strong-pass-123',
            email='owner@example.com',
        )
        self.client.force_login(self.user)


class DashboardViewTests(AuthenticatedViewTestCase):
    def setUp(self):
        super().setUp()
        today = timezone.localdate()

        client = Client.objects.create(
            name='Acme Corp',
            email='hello@acme.com',
            company='Acme',
            phone='1234567890',
            created_by=self.user,
        )
        active_project = Project.objects.create(
            created_by=self.user,
            client=client,
            name='Website Refresh',
            status='In Progress',
            priority='High',
            deadline=today - timedelta(days=2),
        )
        completed_project = Project.objects.create(
            created_by=self.user,
            client=client,
            name='Brand Audit',
            status='Completed',
            priority='Low',
            deadline=today + timedelta(days=10),
        )

        Task.objects.create(
            created_by=self.user,
            project=active_project,
            title='Overdue task',
            assigned_to=self.user,
            status='Pending',
            priority='High',
            deadline=today - timedelta(days=1),
        )
        Task.objects.create(
            created_by=self.user,
            project=active_project,
            title='Due soon task',
            assigned_to=self.user,
            status='In Progress',
            priority='Medium',
            deadline=today + timedelta(days=3),
        )
        Task.objects.create(
            created_by=self.user,
            project=completed_project,
            title='Finished task',
            assigned_to=self.user,
            status='Completed',
            priority='Low',
            deadline=today,
        )
        ActivityLog.objects.create(user=self.user, action_description='Reviewed dashboard')

    def test_dashboard_exposes_kpis_and_workload(self):
        response = self.client.get(reverse('dashboard'))

        self.assertEqual(response.status_code, 200)
        stats = response.context['stats']
        self.assertEqual(stats['clients_count'], 1)
        self.assertEqual(stats['projects_count'], 2)
        self.assertEqual(stats['active_projects'], 1)
        self.assertEqual(stats['overdue_tasks'], 1)
        self.assertEqual(stats['due_soon_tasks'], 1)
        self.assertEqual(stats['completion_rate'], 33)
        self.assertEqual(stats['at_risk_projects'], 1)
        self.assertEqual(len(response.context['upcoming_deadlines']), 2)
        self.assertEqual(response.context['workload_snapshot'][0].open_tasks, 2)


class LoginViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='owner',
            password='strong-pass-123',
            email='owner@example.com',
        )

    def test_login_accepts_email_address(self):
        response = self.client.post(reverse('login'), {
            'username': 'owner@example.com',
            'password': 'strong-pass-123',
        })

        self.assertRedirects(response, reverse('dashboard'))


class ClientListFilterTests(AuthenticatedViewTestCase):
    def setUp(self):
        super().setUp()
        Client.objects.create(name='Acme Corp', email='acme@example.com', company='Acme', created_by=self.user)
        Client.objects.create(name='Beacon Studio', email='beacon@example.com', company='Beacon', created_by=self.user)

    def test_client_search_filters_results(self):
        response = self.client.get(reverse('client_list'), {'q': 'Beacon'})

        self.assertEqual(response.status_code, 200)
        clients = list(response.context['clients'])
        self.assertEqual(len(clients), 1)
        self.assertEqual(clients[0].name, 'Beacon Studio')


class ProjectListFilterTests(AuthenticatedViewTestCase):
    def setUp(self):
        super().setUp()
        today = timezone.localdate()
        client = Client.objects.create(name='Acme Corp', email='acme@example.com', company='Acme', created_by=self.user)
        Project.objects.create(
            created_by=self.user,
            client=client,
            name='Launch Site',
            status='Pending',
            priority='High',
            deadline=today + timedelta(days=4),
        )
        Project.objects.create(
            created_by=self.user,
            client=client,
            name='Internal Wiki',
            status='Completed',
            priority='Low',
            deadline=today + timedelta(days=30),
        )

    def test_project_filters_combine_status_and_priority(self):
        response = self.client.get(reverse('project_list'), {'status': 'Pending', 'priority': 'High'})

        self.assertEqual(response.status_code, 200)
        projects = list(response.context['projects'])
        self.assertEqual(len(projects), 1)
        self.assertEqual(projects[0].name, 'Launch Site')

    def test_project_has_ai_health_summary(self):
        response = self.client.get(reverse('project_list'))

        self.assertEqual(response.status_code, 200)
        project = list(response.context['projects'])[0]
        self.assertTrue(hasattr(project, 'health'))
        self.assertTrue(hasattr(project, 'client_update'))


class TaskListFilterTests(AuthenticatedViewTestCase):
    def setUp(self):
        super().setUp()
        today = timezone.localdate()
        assignee = User.objects.create_user(username='teammate', password='strong-pass-123')
        client = Client.objects.create(name='Acme Corp', email='acme@example.com', company='Acme', created_by=self.user)
        website = Project.objects.create(created_by=self.user, client=client, name='Website', status='In Progress', priority='High')
        mobile = Project.objects.create(created_by=self.user, client=client, name='Mobile App', status='Pending', priority='Medium')

        Task.objects.create(
            created_by=self.user,
            project=website,
            title='Homepage QA',
            assigned_to=assignee,
            status='Pending',
            priority='High',
            deadline=today,
        )
        Task.objects.create(
            created_by=self.user,
            project=mobile,
            title='Sprint planning',
            assigned_to=self.user,
            status='Completed',
            priority='Low',
            deadline=today + timedelta(days=8),
        )

    def test_task_filters_by_project_and_assignee(self):
        assignee = User.objects.get(username='teammate')
        project = Project.objects.get(name='Website')

        response = self.client.get(
            reverse('task_list'),
            {'project': project.id, 'assignee': assignee.id},
        )

        self.assertEqual(response.status_code, 200)
        tasks = list(response.context['tasks'])
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].title, 'Homepage QA')

    def test_smart_sort_adds_ai_priority_data(self):
        response = self.client.get(reverse('task_list'), {'sort': 'smart'})

        self.assertEqual(response.status_code, 200)
        task = list(response.context['tasks'])[0]
        self.assertTrue(hasattr(task, 'ai_priority_score'))
        self.assertTrue(hasattr(task, 'ai_priority_label'))
        self.assertTrue(response.context['project_task_groups'])


class ProfileViewTests(AuthenticatedViewTestCase):
    def test_profile_can_be_updated(self):
        response = self.client.post(reverse('profile'), {
            'first_name': 'Zayn',
            'last_name': 'Ali',
            'email': 'owner@example.com',
        })

        self.assertRedirects(response, reverse('profile'))
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Zayn')
        self.assertEqual(self.user.last_name, 'Ali')
        self.assertEqual(self.user.username, 'owner')


class ProjectCreationIntelligenceTests(AuthenticatedViewTestCase):
    def test_project_create_generates_starter_tasks(self):
        client = Client.objects.create(name='Acme Corp', email='acme@example.com', company='Acme', created_by=self.user)

        response = self.client.post(reverse('project_create'), {
            'client': client.id,
            'name': 'New Website Build',
            'project_type': 'Website',
            'description': 'A fresh marketing site',
            'priority': 'High',
            'status': 'Pending',
            'deadline': '',
            'generate_ai_tasks': '1',
        })

        self.assertRedirects(response, reverse('project_list'))
        project = Project.objects.get(name='New Website Build')
        self.assertEqual(project.project_type, 'Website')
        self.assertGreaterEqual(project.tasks.count(), 4)
        self.assertLessEqual(project.tasks.count(), 6)

    def test_project_create_without_ai_tasks_starts_empty(self):
        client = Client.objects.create(name='Fresh Corp', email='fresh@example.com', company='Fresh', created_by=self.user)

        response = self.client.post(reverse('project_create'), {
            'client': client.id,
            'name': 'Manual Planning Project',
            'project_type': 'General',
            'description': 'I want to add tasks myself',
            'priority': 'Medium',
            'status': 'Pending',
            'deadline': '',
        })

        self.assertRedirects(response, reverse('project_list'))
        project = Project.objects.get(name='Manual Planning Project')
        self.assertEqual(project.tasks.count(), 0)

    def test_project_description_influences_generated_tasks(self):
        client = Client.objects.create(name='Beacon', email='beacon@example.com', company='Beacon', created_by=self.user)

        self.client.post(reverse('project_create'), {
            'client': client.id,
            'name': 'Analytics Workspace',
            'project_type': 'Website',
            'description': 'A dashboard with auth and reporting features',
            'priority': 'High',
            'status': 'Pending',
            'deadline': '',
            'generate_ai_tasks': '1',
        })

        project = Project.objects.get(name='Analytics Workspace')
        task_titles = list(project.tasks.values_list('title', flat=True))
        self.assertIn('Build analytics dashboard modules', task_titles)
        self.assertEqual(len(task_titles), 6)

    def test_project_name_can_drive_more_specific_task_plan(self):
        client = Client.objects.create(name='Nova', email='nova@example.com', company='Nova', created_by=self.user)

        self.client.post(reverse('project_create'), {
            'client': client.id,
            'name': 'Ecommerce Checkout Platform',
            'project_type': 'General',
            'description': 'Includes payment integration and order confirmation flow',
            'priority': 'High',
            'status': 'Pending',
            'deadline': '',
            'generate_ai_tasks': '1',
        })

        project = Project.objects.get(name='Ecommerce Checkout Platform')
        task_titles = list(project.tasks.values_list('title', flat=True))
        self.assertIn('Planning: Define storefront and conversion flow', task_titles)
        self.assertIn('Build cart and checkout journey', task_titles)
        self.assertEqual(len(task_titles), 6)

    def test_project_update_regenerates_only_ai_tasks(self):
        client = Client.objects.create(name='Orbit', email='orbit@example.com', company='Orbit', created_by=self.user)
        project = Project.objects.create(
            created_by=self.user,
            client=client,
            name='Simple Website',
            project_type='Website',
            description='Basic landing page',
            priority='High',
            status='Pending',
        )
        self.client.force_login(self.user)
        from .views import _create_suggested_tasks
        _create_suggested_tasks(project)
        Task.objects.create(
            created_by=self.user,
            project=project,
            title='Manual custom task',
            description='Keep this one',
            priority='High',
            status='Pending',
            is_ai_generated=False,
        )

        response = self.client.post(reverse('project_update', args=[project.id]), {
            'client': client.id,
            'name': 'Realtime Chat Platform',
            'project_type': 'General',
            'description': 'Chat app with notifications and messaging',
            'priority': 'High',
            'status': 'Pending',
            'deadline': '',
            'regenerate_ai_tasks': '1',
        })

        self.assertRedirects(response, reverse('project_list'))
        project.refresh_from_db()
        task_titles = list(project.tasks.order_by('title').values_list('title', flat=True))
        self.assertIn('Manual custom task', task_titles)
        self.assertIn('Planning: Map collaboration use cases', task_titles)
        self.assertIn('Notifications: Wire notification and unread flows', task_titles)
        self.assertLessEqual(project.tasks.filter(is_ai_generated=True).count(), 6)

    def test_task_operations_follow_workflow_order(self):
        client = Client.objects.create(name='Order Co', email='order@example.com', company='Order', created_by=self.user)
        project = Project.objects.create(
            created_by=self.user,
            client=client,
            name='Dashboard Project',
            project_type='General',
            description='Dashboard with analytics',
            priority='High',
            status='Pending',
        )
        from .views import _create_suggested_tasks
        _create_suggested_tasks(project)
        Task.objects.create(
            created_by=self.user,
            project=project,
            title='Manual follow-up',
            description='Custom item',
            priority='Medium',
            status='Pending',
            workflow_order=99,
            is_ai_generated=False,
        )
        response = self.client.get(reverse('task_list'))

        self.assertEqual(response.status_code, 200)
        group = next(item for item in response.context['project_task_groups'] if item['project'].id == project.id)
        ordered_titles = [task.title for task in group['tasks']]
        self.assertEqual(ordered_titles[-1], 'Manual follow-up')


class OwnershipIsolationTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner', password='pass12345', email='owner@example.com')
        self.other = User.objects.create_user(username='other', password='pass12345', email='other@example.com')
        self.admin = User.objects.create_user(username='admin', password='pass12345', email='admin@example.com', role='ADMIN')

        owner_client = Client.objects.create(name='Owner Client', email='owner-client@example.com', company='Owner Co', created_by=self.owner)
        other_client = Client.objects.create(name='Other Client', email='other-client@example.com', company='Other Co', created_by=self.other)
        owner_project = Project.objects.create(created_by=self.owner, client=owner_client, name='Owner Project', status='Pending', priority='High')
        other_project = Project.objects.create(created_by=self.other, client=other_client, name='Other Project', status='Pending', priority='High')
        Task.objects.create(created_by=self.owner, project=owner_project, title='Owner Task', status='Pending', priority='High')
        Task.objects.create(created_by=self.other, project=other_project, title='Other Task', status='Pending', priority='High')

    def test_regular_user_only_sees_own_records(self):
        self.client.force_login(self.owner)

        response = self.client.get(reverse('task_list'))

        self.assertEqual(response.status_code, 200)
        task_titles = [task.title for task in response.context['tasks']]
        self.assertEqual(task_titles, ['Owner Task'])

    def test_admin_can_see_all_records(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse('task_list'))

        self.assertEqual(response.status_code, 200)
        task_titles = sorted(task.title for task in response.context['tasks'])
        self.assertEqual(task_titles, ['Other Task', 'Owner Task'])

    def test_regular_user_only_sees_self_in_assignee_options(self):
        self.client.force_login(self.owner)

        response = self.client.get(reverse('task_create'))

        self.assertEqual(response.status_code, 200)
        assignees = list(response.context['form'].fields['assigned_to'].queryset)
        self.assertEqual([user.username for user in assignees], ['owner'])
