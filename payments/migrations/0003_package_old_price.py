from decimal import Decimal

import django.core.validators
from django.db import migrations, models

# Prices from the new packages design. Only applied where the package still has the value the
# earlier seed gave it, so anything you already changed in Django Admin is left alone.
#   (code, weeks): (previous seeded price, new price, old price shown crossed out)
NEW = {
    ("nutrition", 12): (Decimal("1500.00"), Decimal("2000.00"), None),
    ("gold", 12): (Decimal("1999.00"), Decimal("3000.00"), Decimal("4500.00")),
    ("vip", 12): (None, Decimal("4500.00"), Decimal("6000.00")),
}


def apply_new_prices(apps, schema_editor):
    Package = apps.get_model("payments", "Package")
    for (code, weeks), (prev, price, old) in NEW.items():
        Package.objects.filter(code=code, weeks=weeks, price=prev).update(price=price, old_price=old)


class Migration(migrations.Migration):
    dependencies = [("payments", "0002_seed_packages")]
    operations = [
        migrations.AddField(
            model_name="package", name="old_price",
            field=models.DecimalField(
                blank=True, decimal_places=2, max_digits=10, null=True, verbose_name="Price before discount",
                help_text="Optional. Shown crossed-out with a 'save X' badge. Display only: customers are always charged 'Price'.",
                validators=[django.core.validators.MinValueValidator(Decimal("0.01"))]),
        ),
        migrations.RunPython(apply_new_prices, migrations.RunPython.noop),
    ]
