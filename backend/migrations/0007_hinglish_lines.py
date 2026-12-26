from tortoise import migrations
from tortoise.migrations import operations as ops
from tortoise import fields

class Migration(migrations.Migration):
    dependencies = [('models', '0006_loop_preview')]

    initial = False

    operations = [
        ops.AddField(
            model_name='Commentary',
            name='hinglish',
            field=fields.CharField(null=True, max_length=400),
        ),
    ]
