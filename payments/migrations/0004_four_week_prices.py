from decimal import Decimal

from django.db import migrations

# (code, weeks) -> (previous seed price, new price). Only rows still at the previous seed value are changed,
# so anything edited in Django Admin is left alone.
CHANGES = {
    ("gold", 4): (None, Decimal("1500.00")),
    ("nutrition", 4): (Decimal("799.00"), Decimal("1000.00")),
    ("training", 4): (Decimal("799.00"), Decimal("1000.00")),
}


def forwards(apps, schema_editor):
    Package = apps.get_model("payments", "Package")
    for (code, weeks), (old, new) in CHANGES.items():
        Package.objects.filter(code=code, weeks=weeks, price=old).update(price=new)


class Migration(migrations.Migration):
    dependencies = [("payments", "0003_package_old_price")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
