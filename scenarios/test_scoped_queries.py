"""Run with python3 -m unittest discover -s scenarios -p test_scoped_queries.py."""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from orchestrator.graph_queries import compile_scoped_query
from test_discovery_auth import load_function


class GraphQueryTests(unittest.TestCase):
    def test_traversal_is_parameterized_and_checks_neighbor_membership(self):
        query, params = compile_scoped_query(
            'MATCH (dt_filter)-[r]->(n) RETURN dt_filter, r, n LIMIT 25', 7,
        )
        self.assertEqual(params, {'system_id': 7, 'row_limit': 25})
        self.assertIn('MATCH (_scope_system)-[:CONTAINS]->(n)', query)
        self.assertIn('NOT EXISTS', query)
        self.assertIn('LIMIT $row_limit', query)

    def test_incoming_context_and_counts(self):
        query, params = compile_scoped_query(
            'MATCH (dt_filter)<-[r:CONTAINS]-(s:SystemContext) RETURN count(s) AS total', 1, 50,
        )
        self.assertIn('s = _scope_system', query)
        self.assertEqual(params['row_limit'], 50)

    def test_rejects_scope_escapes_and_writes(self):
        for query in [
            'MATCH (dt_filter)-[r]->(n) RETURN n UNION MATCH (x) RETURN x',
            'MATCH (dt_filter)-[r]->(n) SET n.value = 1 RETURN n',
            'MATCH (dt_filter)-[r]->(n) WITH n MATCH (x) RETURN x',
            'MATCH (dt_filter)-[r]->(n) RETURN apoc.cypher.run("MATCH (x) RETURN x", {})',
            'CALL db.labels() YIELD label RETURN label // dt_filter',
            'MATCH (dt_filter)-[r]->(n) RETURN n; MATCH (x) DELETE x',
            'MATCH (dt_filter)-[r*]->(n) RETURN n',
            'MATCH (dt_filter)-[r]->(dt_filter) RETURN dt_filter',
            'MATCH (dt_filter)-[r]->(n), (x) RETURN n',
        ]:
            with self.subTest(query=query), self.assertRaises(ValueError):
                compile_scoped_query(query, 1)

    def test_endpoint_rejects_unsafe_or_disabled_queries_before_db_access(self):
        class HttpError(Exception):
            def __init__(self, status, message):
                self.status_code = status
                super().__init__(message)

        db = Mock()
        db.cypher_query.return_value = ([], ['n'])
        settings = SimpleNamespace(USE_NEO4J=True)
        endpoint = load_function(Path('orchestrator/api.py'), 'execute_cypher_query', {
            '_get_scoped_system_or_404': lambda *args: SimpleNamespace(id=7),
            'settings': settings, 'compile_scoped_query': compile_scoped_query,
            'db': db, 'HttpError': HttpError, 'ThreadPoolExecutor': ThreadPoolExecutor,
            'FuturesTimeout': FuturesTimeout,
            'neo4j': SimpleNamespace(exceptions=SimpleNamespace(
                CypherSyntaxError=type('CypherSyntaxError', (Exception,), {}),
                ServiceUnavailable=type('ServiceUnavailable', (Exception,), {}))),
        })
        with self.assertRaises(HttpError):
            endpoint(None, 7, SimpleNamespace(query='MATCH (dt_filter) DELETE dt_filter'))
        db.cypher_query.assert_not_called()
        settings.USE_NEO4J = False
        with self.assertRaises(HttpError):
            endpoint(None, 7, SimpleNamespace(query='MATCH (dt_filter)-[r]->(n) RETURN n'))
        db.cypher_query.assert_not_called()
        settings.USE_NEO4J = True
        result = endpoint(None, 7, SimpleNamespace(query='MATCH (dt_filter)-[r]->(n) RETURN n'))
        self.assertEqual(result, {'results': [], 'keys': ['n']})
        self.assertEqual(db.cypher_query.call_args.args[1]['system_id'], 7)


class TemporalQueryTests(unittest.TestCase):
    def run_query(self, **inputs):
        prop = SimpleNamespace(
            property=SimpleNamespace(name='digital_temperature'),
            device_property=SimpleNamespace(name='temperature', device=SimpleNamespace(identifier='physical-42')),
        )
        manager = Mock()
        manager.filter.return_value.select_related.return_value.first.return_value = prop
        manager.filter.return_value.exists.return_value = True
        requests = Mock()
        requests.post.return_value.status_code = 200
        namespace = {
            '_get_scoped_system_or_404': lambda *args: SimpleNamespace(id=7),
            'DigitalTwinInstanceProperty': SimpleNamespace(objects=manager),
            '_scope_system_properties': lambda system: manager,
            'settings': SimpleNamespace(INFLUXDB_TOKEN='test', INFLUXDB_ORGANIZATION='org', INFLUXDB_BUCKET='bucket'),
            'requests': requests, 'json': json,
            '_parse_influx_csv_points': lambda text: [],
            'InfluxTemporalQueryResponseSchema': lambda **kwargs: kwargs,
        }
        function = load_function(Path('orchestrator/api.py'), 'query_temporal_data', namespace)
        payload = dict(dt_property_id=None, dtinstance_id=None, device_identifier=None,
                       property_name=None, measurement='device_data', start=None, stop=None,
                       last_minutes=60, limit=500)
        payload.update(inputs)
        result = function(None, 7, SimpleNamespace(**payload))
        return result, requests.post.call_args.kwargs['data']

    def test_dt_property_resolves_sensor_and_physical_field(self):
        result, query = self.run_query(dt_property_id=9)
        self.assertEqual(result['device_identifier'], 'physical-42')
        self.assertIn('r["sensor"] == "physical-42"', query)
        self.assertIn('r["_field"] == "temperature"', query)

    def test_dt_instance_resolves_physical_field(self):
        _, query = self.run_query(dtinstance_id=3, property_name='digital_temperature')
        self.assertIn('r["sensor"] == "physical-42"', query)
        self.assertIn('r["_field"] == "temperature"', query)

    def test_direct_sensor_and_flux_string_escaping(self):
        sensor = 'sensor" |> union(tables: []) //'
        result, query = self.run_query(device_identifier=sensor)
        self.assertEqual(result['device_identifier'], sensor)
        self.assertIn('r["sensor"] == ' + json.dumps(sensor), query)


if __name__ == '__main__':
    unittest.main()
