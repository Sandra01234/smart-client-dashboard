from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0003_client_project_task_created_by'),
    ]

    operations = [
        migrations.AddField(
            model_name='task',
            name='is_ai_generated',
            field=models.BooleanField(default=False),
        ),
    ]
