# Consultas temporais e de relacionamentos

## Temporal

`POST /api/orchestrator/systems/{system_id}/timeseries/query/` aceita
`device_identifier`, `dt_property_id` ou `dtinstance_id` com `property_name`.
Nas consultas por DT, o sensor é resolvido pelo vínculo físico atual. O campo
é o nome da propriedade física associada, inclusive quando difere do nome digital.
Com `dt_property_id`, um `property_name` explícito continua permitindo selecionar
outro field da measurement. A resposta informa o identificador físico resolvido.
As strings inseridas no Flux são serializadas para evitar introdução de cláusulas.

## Grafo

`POST /api/orchestrator/systems/{system_id}/instances/query/` aceita um
subconjunto de Cypher de leitura, e não Cypher arbitrário:

```cypher
MATCH (dt_filter)-[r:HAS_RELATIONSHIP]->(n:DigitalTwin)
RETURN dt_filter.dt_id, r.relationship, n.dt_id LIMIT 25
```

São permitidos um salto a partir de `dt_filter`, direção de saída, entrada ou
não direcionada, tipo de relacionamento e label opcionais. Os tipos permitidos
são `HAS_RELATIONSHIP`, `HAS_PROPERTY` e `CONTAINS`; os labels são `DigitalTwin`,
`TwinProperty` e `SystemContext`. RETURN aceita variáveis, propriedades e
`count(variavel)` ou `count(DISTINCT variavel)`, com alias opcional.

Escritas, procedimentos, subconsultas, UNION, WITH, WHERE, padrões adicionais,
travessias de tamanho variável e outras expressões são rejeitados antes do acesso
ao banco. Essa restrição é intencional: não é seguro acrescentar um prefixo de
escopo a texto Cypher livre.

O compilador ancora o gêmeo no sistema autorizado e valida o vizinho: outro
gêmeo deve pertencer ao mesmo sistema; uma propriedade deve pertencer ao gêmeo
de origem e não pode ser compartilhada com um gêmeo externo; um contexto deve
ser o próprio sistema solicitado. Os identificadores e o limite são parâmetros.
O limite solicitado é limitado por `CYPHER_QUERY_MAX_ROWS`, também aplicado na
consulta. `USE_NEO4J=False` impede a execução. O diagnóstico Neo4j consulta
somente o nó de contexto do sistema autorizado.

## Validação

Execute `python3 -m unittest discover -s scenarios -p test_scoped_queries.py`.
Os testes isolados exercitam as funções reais da API com banco e HTTP simulados,
resolução temporal, escape Flux, compilação das guardas de escopo e rejeição de
tentativas de escrita/escape. A execução contra InfluxDB e Neo4j reais permanece
necessária antes da avaliação experimental.
