from tortoise import migrations
from tortoise.migrations import operations as ops
from tortoise import fields

class Migration(migrations.Migration):
    dependencies = [('models', '0007_hinglish_lines')]

    initial = False

    operations = [
        ops.CreateModel(
            name='VoiceClip',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('text', fields.CharField(unique=True, max_length=200)),
                ('audio', fields.BinaryField()),
                ('created_at', fields.DatetimeField(auto_now=False, auto_now_add=True)),
            ],
            options={'table': 'voice_clips', 'app': 'models', 'pk_attr': 'id', 'table_description': 'A sentence the commentator has shouted, to use it again. ai/voice.py.'},
            bases=['Model'],
        ),
        ops.AddField(
            model_name='AiDay',
            name='voice_ms',
            field=fields.BigIntField(default=0),
        ),
    ]
