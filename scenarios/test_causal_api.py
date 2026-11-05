"""Isolated tests of the actual endpoint and model methods; no services required."""
import ast
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from test_discovery_auth import load_function


class HttpError(Exception):
    def __init__(self, status_code, message):
        self.status_code = status_code
        super().__init__(message)


class Persisted:
    def save(self, *args, **kwargs):
        self.stored = self.value


def model_class(path, name, methods, namespace):
    tree = ast.parse(Path(path).read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)
    cls.bases = [ast.Name(id='Persisted', ctx=ast.Load())]
    cls.body = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in methods]
    namespace['Persisted'] = Persisted
    exec(compile(ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[])), path, 'exec'), namespace)
    return namespace[name]


class CausalTests(unittest.TestCase):
    def setUp(self):
        self.physical_class = model_class('facade/models.py', 'Property', {'save', '_create_mock_response'}, {
            'RPCCallTypes': SimpleNamespace(WRITE='WRITE'),
            'USE_INFLUX_TO_EVALUATE': False,
        })
        self.digital_class = model_class('orchestrator/models.py', 'DigitalTwinInstanceProperty', {'save', 'causal'}, {})
        self.physical_class.objects = Mock()
        self.physical_class.objects.get.return_value.value = '20.0'
        self.digital_class.objects = Mock()
        self.digital_class.objects.get.return_value.value = '20.0'
        self.digital_class.DoesNotExist = type('DoesNotExist', (Exception,), {})
        self.physical = self.physical_class()
        self.physical.id = 8
        self.physical.name = 'temperature'
        self.physical.value = '20.0'
        self.physical.rpc_write_method = 'setTemperature'
        self.physical.device = SimpleNamespace(name='Sensor')
        self.response = Mock(status_code=200)
        self.response.json.return_value = {'temperature': 23.5}
        self.physical.call_rpc = Mock(return_value=self.response)
        self.physical.get_value = lambda: self.physical.value
        self.digital = self.digital_class()
        self.digital.id = 105
        self.digital.value = '20.0'
        self.digital.property = SimpleNamespace(name='temperature', isCausal=lambda: True)
        self.digital.dtinstance = SimpleNamespace(id=21)
        self.digital.device_property = self.physical
        self.digital.device_property_id = 8
        scope = Mock()
        scope.filter.return_value.exists.return_value = True
        self.scope = scope
        self.endpoint = load_function(Path('orchestrator/api.py'), 'update_causal_property', {
            '_get_scoped_system_or_404': lambda *args: None,
            'get_object_or_404': lambda model, **kwargs: self.digital if model is self.digital_class else SimpleNamespace(model=SimpleNamespace(system=7)),
            'DigitalTwinInstance': object(), 'DigitalTwinInstanceProperty': self.digital_class,
            '_scope_system_properties': lambda system: scope,
            'HttpError': HttpError,
            'DigitalTwinInstancePropertySchema': SimpleNamespace(from_instance=lambda instance: {
                'id': instance.id, 'property': instance.property.name,
                'value': str(instance.value), 'is_causal': instance.causal(),
            }),
        })

    def invoke(self, value=23.5):
        with redirect_stdout(StringIO()), patch.dict(sys.modules, {
            'django.conf': SimpleNamespace(settings=SimpleNamespace()),
        }):
            return self.endpoint(None, 7, 21, 105, SimpleNamespace(value=value, correlation_id='test'))

    def test_success_propagates_numeric_value_without_false_rollback(self):
        result = self.invoke()
        self.physical.call_rpc.assert_called_once_with('WRITE')
        self.assertEqual(self.physical.stored, '23.5')
        self.assertEqual(self.digital.stored, '23.5')
        self.assertEqual(result, {'id': 105, 'property': 'temperature', 'value': '23.5', 'is_causal': True})

    def test_timeout_restores_both_values_and_returns_504(self):
        self.response.status_code = 504
        with self.assertRaises(HttpError) as error:
            self.invoke()
        self.assertEqual(error.exception.status_code, 504)
        self.assertEqual(self.digital.stored, '20.0')
        self.assertEqual(self.physical.stored, '20.0')

    def test_gateway_error_returns_502(self):
        self.response.status_code = 500
        with self.assertRaises(HttpError) as error:
            self.invoke()
        self.assertEqual(error.exception.status_code, 502)
        self.assertEqual(self.digital.stored, '20.0')

    def test_failure_preserves_empty_previous_digital_value(self):
        self.digital_class.objects.get.return_value.value = ''
        self.response.status_code = 504
        with self.assertRaises(HttpError):
            self.invoke()
        self.assertEqual(self.digital.stored, '')

    def test_confirmed_value_can_differ_from_requested_value(self):
        self.response.json.return_value = {'temperature': 22.0}
        self.assertEqual(self.invoke()['value'], '22.0')

    def test_metrics_failure_does_not_hide_successful_actuation(self):
        self.physical_class.save.__globals__.update(USE_INFLUX_TO_EVALUATE=True, INFLUXDB_TOKEN='test')
        self.physical.write_influx = Mock(side_effect=OSError('metrics unavailable'))
        self.assertEqual(self.invoke()['value'], '23.5')

    def test_schema_calls_causal_method(self):
        tree = ast.parse(Path('orchestrator/schemas.py').read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'DigitalTwinInstancePropertySchema')
        method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'from_instance')
        method.decorator_list = []
        def schema(**values):
            self.assertIs(type(values['is_causal']), bool)
            return values
        namespace = {'DigitalTwinInstancePropertySchema': schema}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])), 'schema', 'exec'), namespace)
        self.assertTrue(namespace['from_instance'](self.digital)['is_causal'])

    def test_malformed_success_is_not_acknowledgement(self):
        for body in [{}, [], {'temperature': None}]:
            with self.subTest(body=body):
                self.response.json.return_value = body
                with self.assertRaises(HttpError) as error:
                    self.invoke()
                self.assertEqual(error.exception.status_code, 502)
                self.assertEqual(self.digital.stored, '20.0')

    def test_noncausal_unbound_or_unconfigured_rejected_before_rpc(self):
        self.digital.property.isCausal = lambda: False
        with self.assertRaises(HttpError) as error:
            self.invoke()
        self.assertEqual(error.exception.status_code, 400)
        self.digital.property.isCausal = lambda: True
        self.physical.rpc_write_method = ''
        with self.assertRaises(HttpError) as error:
            self.invoke()
        self.assertEqual(error.exception.status_code, 409)
        self.digital.device_property = None
        with self.assertRaises(HttpError) as error:
            self.invoke()
        self.assertEqual(error.exception.status_code, 409)
        self.physical.call_rpc.assert_not_called()

    def test_nonpropagating_save_does_not_send_rpc(self):
        with redirect_stdout(StringIO()):
            self.digital.value = '24.0'
            response = self.digital.save(propagate_to_device=False)
        self.assertIsNone(response)
        self.assertEqual(self.digital.stored, '24.0')
        self.physical.call_rpc.assert_not_called()

    def test_cross_organization_binding_rejected_before_rpc(self):
        self.scope.filter.return_value.exists.return_value = False
        with self.assertRaises(HttpError) as error:
            self.invoke()
        self.assertEqual(error.exception.status_code, 409)
        self.physical.call_rpc.assert_not_called()


if __name__ == '__main__':
    unittest.main()
