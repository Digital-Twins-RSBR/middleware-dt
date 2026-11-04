"""Compile a deliberately restricted, read-only Cypher traversal language.

Never pass unchecked client Cypher to the database. Only one-hop traversals
from dt_filter and simple projections/counts are accepted here.
"""
import re


def compile_scoped_query(query, system_id, max_rows=1000):
    identifier = r"[A-Za-z_][A-Za-z0-9_]*"
    node = rf"\(\s*(?P<node>{identifier})(?:\s*:\s*(?P<label>DigitalTwin|TwinProperty|SystemContext))?\s*\)"
    edge = rf"\[\s*(?P<edge>{identifier})(?:\s*:\s*(?P<type>HAS_RELATIONSHIP|HAS_PROPERTY|CONTAINS))?\s*\]"
    pattern = (
        rf"\s*MATCH\s*\(\s*dt_filter\s*\)\s*"
        rf"(?P<left><-|-){edge}(?P<right>->|-)\s*{node}"
        rf"\s+RETURN\s+(?P<projection>.+?)(?:\s+LIMIT\s+(?P<limit>[0-9]+))?\s*"
    )
    match = re.fullmatch(pattern, query, re.IGNORECASE)
    if not match:
        raise ValueError("Use MATCH (dt_filter)-[r:TYPE]->(n) RETURN projections [LIMIT n]; only single-hop read traversals are supported")
    parts = match.groupdict()
    if parts['left'] == '<-' and parts['right'] == '->':
        raise ValueError("Invalid traversal direction")
    names = {'dt_filter', parts['node'], parts['edge']}
    if len(names) != 3 or any(name.startswith('_scope') for name in names):
        raise ValueError("Traversal variables must be distinct and cannot use reserved names")
    projections = []
    for expression in parts['projection'].split(','):
        item = re.fullmatch(
            rf"\s*(?P<value>{identifier}(?:\.{identifier})?|count\(\s*(?:DISTINCT\s+)?{identifier}\s*\))"
            rf"(?:\s+AS\s+(?P<alias>{identifier}))?\s*", expression, re.IGNORECASE,
        )
        if not item:
            raise ValueError("Only variables, properties and count(variable) may be returned")
        value = item['value']
        variable = re.sub(r'^count\(\s*(?:DISTINCT\s+)?', '', value, flags=re.IGNORECASE).split('.')[0].strip(' )')
        if variable not in names:
            raise ValueError("Unknown projection variable")
        projections.append(value + (f" AS {item['alias']}" if item['alias'] else ''))
    n, r = parts['node'], parts['edge']
    # Rebuild the pattern from validated identifiers; no free-form clauses survive.
    relation_type = f":{parts['type'].upper()}" if parts['type'] else ''
    label = f":{parts['label']}" if parts['label'] else ''
    limit = max(1, min(int(parts['limit'] or max_rows), int(max_rows)))
    cypher = f"""
MATCH (_scope_system:SystemContext {{system_id: $system_id}})-[:CONTAINS]->(dt_filter:DigitalTwin)
MATCH (dt_filter){parts['left']}[{r}{relation_type}]{parts['right']}({n}{label})
WHERE (
    (type({r}) = 'HAS_RELATIONSHIP' AND {n}:DigitalTwin
        AND EXISTS {{ MATCH (_scope_system)-[:CONTAINS]->({n}) }})
    OR (type({r}) = 'HAS_PROPERTY' AND {n}:TwinProperty
        AND EXISTS {{ MATCH (dt_filter)-[:HAS_PROPERTY]->({n}) }}
        AND NOT EXISTS {{ MATCH (_scope_other:DigitalTwin)-[:HAS_PROPERTY]->({n})
            WHERE NOT EXISTS {{ MATCH (_scope_system)-[:CONTAINS]->(_scope_other) }} }})
    OR (type({r}) = 'CONTAINS' AND {n} = _scope_system)
)
RETURN {', '.join(projections)}
LIMIT $row_limit
"""
    return cypher, {'system_id': int(system_id), 'row_limit': limit}
