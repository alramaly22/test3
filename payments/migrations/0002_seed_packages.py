from decimal import Decimal

from django.db import migrations

# Prices copied from the website as it is today (home.js PRICES). None = not set yet -> set it in Django Admin.
SEED = [
    ("gold", "Golden Package", 4, None, 10),
    ("gold", "Golden Package", 12, Decimal("1999.00"), 11),
    ("vip", "VIP Package", 12, None, 20),
    ("nutrition", "Nutrition Program Only", 4, Decimal("799.00"), 30),
    ("nutrition", "Nutrition Program Only", 12, Decimal("1500.00"), 31),
    ("training", "Training Program Only", 4, Decimal("799.00"), 40),
    ("training", "Training Program Only", 12, Decimal("1500.00"), 41),
]


def seed(apps, schema_editor):
    Package = apps.get_model("payments", "Package")
    for code, name, weeks, price, order in SEED:
        # get_or_create: re-running never overwrites prices you changed in the admin
        Package.objects.get_or_create(
            code=code, weeks=weeks,
            defaults={"name": name, "price": price, "currency": "EGP", "sort_order": order},
        )


class Migration(migrations.Migration):
    dependencies = [("payments", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
