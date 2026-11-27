"""Real ORM regression tests with an isolated in-memory SQLite database.

Run in an image containing the current code (no services/network required):
docker run --rm -i --network none --entrypoint python middleware-dt-middleware - < scenarios/test_binding_organization.py
"""
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from django.conf import settings

settings.configure(
    SECRET_KEY='binding-tests-only', USE_NEO4J=False, USE_INFLUX_TO_EVALUATE=False,
    INFLUXDB_HOST='unused', INFLUXDB_PORT=8086, INFLUXDB_BUCKET='unused',
    INFLUXDB_ORGANIZATION='unused', INFLUXDB_TOKEN='unused',
    INSTALLED_APPS=['django.contrib.auth', 'django.contrib.contenttypes', 'core', 'facade', 'orchestrator'],
    DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
    DEFAULT_AUTO_FIELD='django.db.models.AutoField',
)

import django
django.setup()

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection, models
from core.models import Organization, OrganizationMembership, GatewayIOT
from facade.models import Device, Property
from orchestrator.models import SystemContext, DTDLModel, ModelElement, DigitalTwinInstance, DigitalTwinInstanceProperty


def store(model_class, **values):
    """Create fixtures without parser, automatic binding or physical RPC effects."""
    instance = model_class(**values)
    models.Model.save(instance)
    return instance


class BindingOrganizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with connection.schema_editor() as editor:
            for model in apps.get_models():
                for field in model._meta.local_fields:
                    if isinstance(field, models.CharField) and field.max_length is None:
                        field.max_length = 255
                editor.create_model(model)

    def setUp(self):
        number = Organization.objects.count()
        self.organization = Organization.objects.create(name=f'A-{number}')
        self.other = Organization.objects.create(name=f'B-{number}')
        # Even a user with access to both organizations must not mix bindings.
        self.user = get_user_model().objects.create(username=f'tester-{number}', is_superuser=True)
        for org in (self.organization, self.other):
            OrganizationMembership.objects.create(user=self.user, organization=org)
        self.gateway = store(GatewayIOT, name='Gateway', url='http://unused', organization=self.organization)
        self.system = SystemContext.objects.create(name='System', organization=self.organization)
        self.model = store(DTDLModel, system=self.system, name='AirConditioner', dtdl_id='dtmi:test:AC;1', specification={})
        self.element = ModelElement.objects.create(
            dtdl_model=self.model, element_id='temperature', element_type='Property',
            name='temperature', schema='double',
            supplement_types=['dtmi:dtdl:extension:causal:v1:Causal'],
        )
        self.twin = store(DigitalTwinInstance, model=self.model, name='House 1')
        self.digital = store(DigitalTwinInstanceProperty, dtinstance=self.twin, property=self.element, value='20')

    def physical(self, organization, metadata='', name='House 1'):
        device = store(Device, name=name, identifier=f'device-{Device.objects.count()}',
                       user=self.user, gateway=self.gateway, organization=organization, metadata=metadata)
        return store(Property, device=device, name='temperature', type='Double', value='20')

    def suggest(self, score=0.8):
        with patch('orchestrator.helpers.compute_similarity', return_value=score) as scorer:
            with redirect_stdout(io.StringIO()):
                self.digital.suggest_device_binding()
            return scorer

    def test_foreign_candidate_is_never_scored_even_if_it_would_score_higher(self):
        self.physical(self.other, metadata='outside')
        local = self.physical(self.organization, metadata='inside')
        with patch('orchestrator.helpers.compute_similarity', side_effect=lambda a, b: 0.99 if 'outside' in b else 0.7) as scorer:
            with redirect_stdout(io.StringIO()):
                self.digital.suggest_device_binding()
        self.assertEqual(self.digital.device_property_id, local.id)
        self.assertEqual(scorer.call_count, 1)
        self.assertNotIn('outside', scorer.call_args.args[1])

    def test_only_foreign_candidates_leave_property_unbound(self):
        self.physical(self.other)
        self.suggest().assert_not_called()
        self.assertIsNone(self.digital.device_property_id)

    def test_system_without_organization_does_not_search_unscoped_candidates(self):
        self.system.organization = None
        self.system.save(update_fields=['organization'])
        self.physical(self.organization)
        self.suggest().assert_not_called()
        self.assertIsNone(self.digital.device_property_id)

    def test_device_without_organization_is_not_a_candidate(self):
        self.physical(None)
        self.suggest().assert_not_called()
        self.assertIsNone(self.digital.device_property_id)

    def test_used_physical_property_is_excluded(self):
        physical = self.physical(self.organization)
        another_twin = store(DigitalTwinInstance, model=self.model, name='House 1 other')
        store(DigitalTwinInstanceProperty, dtinstance=another_twin, property=self.element, device_property=physical)
        self.suggest().assert_not_called()
        self.assertIsNone(self.digital.device_property_id)

    def test_existing_binding_is_preserved(self):
        physical = self.physical(self.organization)
        self.digital.device_property = physical
        self.suggest().assert_not_called()
        self.assertEqual(self.digital.device_property_id, physical.id)

    def test_threshold_is_unchanged(self):
        physical = self.physical(self.organization)
        self.suggest(score=0.59)
        self.assertIsNone(self.digital.device_property_id)
        self.suggest(score=0.60)
        self.assertEqual(self.digital.device_property_id, physical.id)

    def test_root_name_filter_is_unchanged(self):
        self.physical(self.organization, name='Different root')
        self.suggest().assert_not_called()
        self.assertIsNone(self.digital.device_property_id)

    def test_association_workflow_persists_only_same_organization(self):
        self.physical(self.other)
        physical = self.physical(self.organization)
        with patch('orchestrator.helpers.compute_similarity', return_value=0.9):
            with redirect_stdout(io.StringIO()):
                DigitalTwinInstanceProperty.associate_all_for_instance(self.twin)
        self.digital.refresh_from_db()
        self.assertEqual(self.digital.device_property_id, physical.id)


if __name__ == '__main__':
    unittest.main()
