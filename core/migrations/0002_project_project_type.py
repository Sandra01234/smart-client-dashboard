from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='project',
            name='project_type',
            field=models.CharField(
                choices=[
                    ('General', 'General'),
                    ('Website', 'Website'),
                    ('Mobile App', 'Mobile App'),
                    ('Marketing', 'Marketing'),
                    ('Design', 'Design'),
                    ('Consulting', 'Consulting'),
                ],
                default='General',
                max_length=30,
            ),
        ),
    ]
