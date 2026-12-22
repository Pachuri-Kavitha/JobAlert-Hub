from django.contrib.auth.hashers import make_password
from django.db import migrations, models


def hash_existing_passwords(apps, schema_editor):
    Customer = apps.get_model("delivery", "Customer")
    database = schema_editor.connection.alias
    for customer in Customer.objects.using(database).only("pk", "password").iterator():
        customer.password = make_password(customer.password)
        customer.save(using=database, update_fields=["password"])


class Migration(migrations.Migration):

    dependencies = [
        ("delivery", "0003_customer_role_alter_jobnotification_company_logo_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="customer",
            name="password",
            field=models.CharField(max_length=128),
        ),
        migrations.RunPython(hash_existing_passwords),
    ]
