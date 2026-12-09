from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = 'accounts'

    def ready(self):
        from django.db.models.signals import post_migrate

        def create_roles(sender, **kwargs):
            from django.contrib.auth.models import Group
            for name in ("Administrador", "Recrutador", "Visualizador"):
                Group.objects.get_or_create(name=name)

        post_migrate.connect(create_roles, dispatch_uid="accounts_create_roles")
