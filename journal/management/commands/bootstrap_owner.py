import os
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.management.base import BaseCommand,CommandError
from django.core.exceptions import ValidationError
from django.db import transaction

class Command(BaseCommand):
    help='Optionally create first owner using environment variables; never resets an existing account.'
    @transaction.atomic
    def handle(self,*args,**options):
        username=os.getenv('BOOTSTRAP_ADMIN_USERNAME','').strip()
        password=os.getenv('BOOTSTRAP_ADMIN_PASSWORD','')
        User=get_user_model()
        if not username and not password: return
        if not username or not password: raise CommandError('Both BOOTSTRAP_ADMIN variables required')
        if User.objects.filter(is_superuser=True).exists(): return
        if User.objects.filter(username=username).exists(): raise CommandError('Username already exists')
        user=User(username=username,is_staff=True,is_superuser=True)
        try: validate_password(password,user)
        except ValidationError as exc: raise CommandError('Choose a stronger bootstrap password') from exc
        user.set_password(password);user.full_clean();user.save()
        self.stdout.write('Initial owner created. Remove bootstrap variables now.')
