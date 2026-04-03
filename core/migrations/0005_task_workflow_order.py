from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0004_task_is_ai_generated'),
    ]

    operations = [
        migrations.AddField(
            model_name='task',
            name='workflow_order',
            field=models.PositiveIntegerField(default=0),
        ),
    ]
