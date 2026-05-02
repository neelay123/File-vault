# Generated migration for WordIndex and FileWordIndex models

from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):

    dependencies = [
        ('files', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='WordIndex',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('word', models.CharField(db_index=True, max_length=255, unique=True)),
                ('file_count', models.IntegerField(default=0)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'indexes': [
                    models.Index(fields=['word'], name='files_wordi_word_7a1c3e_idx'),
                    models.Index(fields=['file_count'], name='files_wordi_file_co_8b2d4f_idx'),
                ],
            },
        ),
        migrations.CreateModel(
            name='FileWordIndex',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('occurrence_count', models.IntegerField(default=1)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('file', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='word_links', to='files.file')),
                ('word_index', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='file_links', to='files.wordindex')),
            ],
            options={
                'unique_together': {('word_index', 'file')},
                'indexes': [
                    models.Index(fields=['word_index', 'file'], name='files_filew_word_in_9c3e5a_idx'),
                    models.Index(fields=['file'], name='files_filew_file_id_4d6f7b_idx'),
                ],
            },
        ),
    ]

