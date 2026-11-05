# Atuação causal pela API

`PUT /api/orchestrator/systems/{system_id}/instances/{dtinstance_id}/properties/{property_id}/`
recebe `{"value": 23.5, "correlation_id": "exemplo-001"}`. Apenas `value`
é obrigatório. O usuário precisa ter acesso ao sistema. A propriedade deve ser
causal, ter associação física na organização do sistema e um método de escrita RPC.

O endpoint chama `DigitalTwinInstanceProperty.save(propagate_to_device=True)`;
esse método chama `Property.save()`, que envia o RPC bidirecional ao ThingsBoard.
O retorno HTTP 200 deve conter um objeto JSON com o nome da propriedade física
como chave e seu valor confirmado, não nulo. Um retorno vazio, inválido ou sem
essa chave não é considerado confirmação.

Em sucesso, a resposta HTTP 200 segue `DigitalTwinInstancePropertySchema`:

```json
{"id": 105, "property": "temperature", "value": "23.5", "is_causal": true}
```

Os identificadores e valores acima são ilustrativos. O valor é convertido para
texto; o estado digital final acompanha o valor confirmado pela resposta física,
mesmo que este seja diferente do valor solicitado. Não há leitura física
independente posterior à resposta RPC.

Propriedades não causais são rejeitadas com 400. Ausência de associação, associação
fora da organização ou ausência de método de escrita são rejeitadas com 409,
antes de alterar o estado ou enviar comandos.

Em falha RPC, o modelo restaura o valor digital anterior e conserva o valor físico
local anterior. O endpoint retorna 504 para status RPC 408/504 e 502 para outras
falhas ou confirmação inválida, com `detail` explicativo. Isso não desfaz uma
atuação física que possa ter ocorrido antes de um timeout, nem constitui uma
transação distribuída. Exceções de persistência/sinais não têm compensação geral.
Falhas na gravação auxiliar das métricas de `Property.save()` são registradas
sem ocultar uma resposta RPC bem-sucedida.

Este PUT deixou de ter semântica de callback: clientes que enviavam respostas de
dispositivos para ele não devem fazê-lo, pois agora provoca atuação. O listener
de telemetria continua usando `update()` sem repropagar; chamadas internas que
precisem somente atualizar estado podem usar `save(propagate_to_device=False)`.

Validação isolada, sem serviços:

```bash
python3 -m unittest discover -s scenarios -p test_causal_api.py
```

Os testes executam os métodos reais de persistência com uma base simulada e RPC
simulado; não substituem a validação integrada com Django, PostgreSQL e ThingsBoard.
