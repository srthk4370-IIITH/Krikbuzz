from tortoise import migrations
from tortoise.migrations import operations as ops
from tortoise import fields

class Migration(migrations.Migration):
    dependencies = [('models', '0002_longer_commentary')]

    initial = False

    operations = [
        ops.CreateModel(
            name='AiDay',
            fields=[
                ('day', fields.CharField(primary_key=True, unique=True, db_index=True, max_length=10)),
                ('tokens_in', fields.BigIntField(default=0)),
                ('tokens_out', fields.BigIntField(default=0)),
            ],
            options={'table': 'ai_days', 'app': 'models', 'pk_attr': 'day', 'table_description': 'How many tokens the AI used on one day, over all processes. ai/budget.py.'},
            bases=['Model'],
        ),
    ]
