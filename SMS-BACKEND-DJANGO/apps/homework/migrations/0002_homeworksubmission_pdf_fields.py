from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("homework", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="homeworksubmission",
            name="file",
            field=models.FileField(blank=True, null=True, upload_to="homework-submissions/"),
        ),
        migrations.AddField(
            model_name="homeworksubmission",
            name="file_name",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.AddField(
            model_name="homeworksubmission",
            name="file_url",
            field=models.CharField(blank=True, default="", max_length=500),
        ),
    ]
