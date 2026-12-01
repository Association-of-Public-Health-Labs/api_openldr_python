# Contrato do indicador/report — preencher antes de implementar

Estado: proposta / validado / implementado. Identificador, responsável,
data, branch e commit de referência: **por preencher**.

## Objectivo e referência

- Módulo: CrAg / TB-LAM / CD4 / EPTS / outro.
- Nome e definição funcional do indicador/report.
- Consumidor, pergunta de negócio e responsável pela aprovação.
- ID/URL Metabase, SQL ou outra referência; versão/data da definição.
- Exemplo agregado esperado, com os filtros exactos e data da extracção.

Não incluir credenciais, tokens, nomes ou identificadores reais de pacientes.

## Fonte e regras de contagem

- Motor/versão, base/schema/tabela/view e bind previsto.
- Campos usados, tipos/unidades e granularidade da fonte.
- Unidade de contagem: pessoas / amostras / testes / eventos / outra.
- Joins/cardinalidade, duplicados, retestes e chave de deduplicação.
- Critérios de inclusão/exclusão e tratamento de NULL/valores desconhecidos.
- Numerador, denominador, resultados/categorias e arredondamento, quando aplicáveis.
- Campo de data, fuso, limites inclusivos/exclusivos e frescura dos dados.

## Contrato HTTP proposto

- Método e caminho; indicar claramente que não estão publicados enquanto forem proposta.
- Parâmetros: nome, tipo, obrigatoriedade, valores permitidos, defaults e limites.
- Corpo e esquema da resposta, ordenação, paginação/limites e resultado vazio.
- Exemplos sintéticos de sucesso e erros 400/401/403/500, segundo o contrato da API.
- Compatibilidade: rota nova MINOR ou alteração compatível/incompatível de rota existente.

## Acesso, auditoria e cache

- Política legada: papéis e restrições por organização/unidade, quando aplicáveis.
- Política Clerk: dashboard/capacidade e exigência de `patientData`.
- Contas de serviço: autorização explícita ou recusa.
- Classificação agregado/identificável e auditoria necessária.
- Cache: filtros que distinguem entradas, validade e autorização antes de leitura.
- Campos que nunca podem aparecer em logs ou mensagens de erro.

## Evidência e aceitação

| Cenário | Filtros/amostra sintética | Resultado esperado | Evidência obtida |
| --- | --- | --- | --- |
| Referência aprovada | Preencher | Preencher | Pendente |
| Vazio e NULL | Preencher | Preencher | Pendente |
| Duplicado/reteste | Preencher | Preencher | Pendente |
| Fronteira temporal | Preencher | Preencher | Pendente |
| Acesso permitido/proibido | Preencher | 200/403, conforme política | Pendente |
| Conta inactiva/JWT anterior | Preencher | 401 | Pendente |
| Filtro inválido | Preencher | 400 antes da consulta | Pendente |
| Volume e motor real | Preencher | Plano/tempo/memória revistos | Pendente |

Registar quem validou a definição, a comparação com a referência, os testes,
as limitações e a ordem de publicação. Seguir a
[integração de módulos](../module-integration.md) e o
[roteiro de publicação](../release-checklist.md).
