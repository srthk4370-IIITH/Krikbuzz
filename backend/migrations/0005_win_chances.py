from tortoise import migrations
from tortoise.migrations import operations as ops
from tortoise.fields.base import OnDelete
from tortoise import fields

class Migration(migrations.Migration):
    dependencies = [('models', '0004_push_subscriptions')]

    initial = False

    operations = [
        ops.CreateModel(
            name='WinChance',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('loop', fields.ForeignKeyField('models.Loop', source_field='loop_id', db_constraint=True, to_field='id', related_name=False, on_delete=OnDelete.RESTRICT)),
                ('innings', fields.SmallIntField()),
                ('over', fields.SmallIntField()),
                ('chance', fields.SmallIntField()),
                ('why', fields.CharField(max_length=300)),
            ],
            options={'table': 'win_chances', 'app': 'models', 'unique_together': (('loop', 'innings', 'over'),), 'pk_attr': 'id', 'table_description': "The AI's estimate after one over: ai/win_chance.py."},
            bases=['Model'],
        ),
    ]
