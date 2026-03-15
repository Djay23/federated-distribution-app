from django.test import TestCase
from django.apps import apps
from django.db.models import JSONField

class US60DatabaseNormalizationTests(TestCase):
    '''
    Tests US 60: As a node admin, I don't want arrays to be stored in 
    database fields, so that my node won't get slower over time.
    '''
    def _get_local_app_models(self):
        """
        Dynamically collect models from all user-defined apps,
        excluding Django internals and third-party packages.
        """
        excluded_prefixes = ('django.', 'rest_framework', 'allauth', 'corsheaders')
        models = []
        for app_config in apps.get_app_configs():
            if not any(app_config.name.startswith(p) for p in excluded_prefixes):
                models.extend(app_config.get_models())
        return models

    def test_no_json_or_array_fields_in_any_model(self):
        """
        US 60: No model field across any local app should be a JSONField
        or ArrayField, ensuring the database stays normalized over time.
        """
        violations = []

        for model in self._get_local_app_models():
            for field in model._meta.get_fields(include_parents=False):
                # Skip reverse relations — they have no column in the DB
                if not hasattr(field, 'column'):
                    continue

                if isinstance(field, JSONField):
                    violations.append(
                        f"{model.__name__}.{field.name} is a JSONField"
                    )

                if field.__class__.__name__ == 'ArrayField':
                    violations.append(
                        f"{model.__name__}.{field.name} is an ArrayField"
                    )

        self.assertEqual(
            violations, [],
            "US 60 violations found — arrays/JSON stored directly in DB fields:\n  "
            + "\n  ".join(violations)
        )

    def test_many_to_many_uses_junction_table_not_json(self):
        """
        US 60 (supplementary): Any many-to-many relationship must use a
        proper junction/through table rather than a serialized field.
        Checks that ManyToManyFields have an explicit through model defined
        with its own primary key — proving relational normalization.
        """
        violations = []

        for model in self._get_local_app_models():
            for field in model._meta.get_fields(include_parents=False):
                if field.__class__.__name__ == 'ManyToManyField':
                    through = field.remote_field.through
                    # Auto-created through tables are unnamed intermediaries
                    # — flag these as they encourage denormalized workarounds
                    if through._meta.auto_created:
                        violations.append(
                            f"{model.__name__}.{field.name} uses an auto-created "
                            f"M2M table — consider an explicit through model"
                        )

        self.assertEqual(
            violations, [],
            "US 60: Implicit M2M tables found. Define explicit through models "
            "to keep schema normalized:\n  " + "\n  ".join(violations)
        )
