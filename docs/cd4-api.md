# CD4 — contrato corrigido (API 3.0.0)

Esta versão substitui o contrato inicial CD4 de 2.2.0, após revisão do utilizador.
Mantém os dois caminhos de agregados e acrescenta o drill-down de pacientes.
Os outros módulos conservam os seus contratos. Não há dashboard nesta entrega.

## Endpoints e respostas

| GET | Resposta |
| --- | --- |
| `/hiv/ad/cd4/summary/indicators/` | Lista de agregados geográficos do período |
| `/hiv/ad/cd4/summary/indicators_by_month/` | Lista de agregados geográficos por ano/mês |
| `/hiv/ad/cd4/patients/by_facility/` | Página de pacientes identificáveis autorizados |

Os agregados seguem VL/EID: array JSON, `requesting_facility`, contagens,
`start_date` e `end_date`. Província é o agrupamento por defeito. Incluem também
as coordenadas `province`, `district`, `health_facility` até ao nível solicitado,
para distinguir distritos/unidades com nomes iguais. Não há envelope
`data/totals/meta`. Uma fonte sem geografias no recorte devolve `[]`.

A série mensal preenche meses vazios apenas nas geografias presentes em pelo
menos uma das duas populações do período. Usa `year` e `month`; não somar
meses para obter pessoas distintas do período. Não existe total nacional
separado: somar contagens entre geografias do mesmo pedido de período e
recalcular as percentagens sobre as bases, sem fazer média de percentagens.
Pedidos executados com filtros diferentes podem sobrepor pessoas.

Exemplo de linha de agregado (campos de qualidade omitidos neste exemplo):

```json
{
  "requesting_facility": "Niassa",
  "province": "Niassa",
  "registered_patients": 20,
  "tested_patients": 10,
  "result_available_patients": 8,
  "low_cd4_patients": 2,
  "result_available_percent": 80.0,
  "low_cd4_percent": 25.0,
  "start_date": "2026-10-01",
  "end_date": "2026-10-31"
}
```

## Requests e drill-down

Reutilizam-se o parser comum e os parâmetros Swagger `IntervalDates`,
`ProvinceParameter`, `DistrictParameter`, `HealthFacilityParameter`,
`FacilityType` e `DisaggregationParameter`. A definição `Facilities` descreve
cadastros de unidades (código, latitude, etc.), não indicadores: por isso não
é usada como schema de uma linha de métricas CD4.

| Parâmetro | Regra |
| --- | --- |
| `interval_dates` | Duas datas ISO inclusivas, CSV ou repetidas. Omissão: janela comum dos últimos 12 meses. Máximo 367 dias; limite SQL datetime 1753-01-01 a 9999-12-30 |
| `province`, `district` | Nomes solicitantes exactos, repetidos ou CSV; filtros combinados por intersecção |
| `health_facility` | Nome exacto de `RequestingFacilityName`, como nos outros módulos; não é código |
| `facility_type` | `province` (defeito), `district`, `health_facility` |
| `disaggregation` | `true/True/1/yes` desce um nível: província → distrito → unidade. Falso mantém o nível. No nível unidade não sobe nem autoriza pacientes |
| `age_group` | `lt15` ou `ge15`, por `AgeInYears`; omissão inclui idades desconhecidas |
| `test_date_basis` | Só agregados: `analysis` (defeito) ou `authorised` |
| `date_basis` | Só pacientes: `registration` (defeito), `analysis` ou `authorised` |
| `result_type` | Só pacientes: `available`, `low`, `missing`, `unparsed`, `negative`, `rejected`; omissão inclui todas as classes |
| `page`, `per_page` | Só pacientes: inteiros positivos, defeitos 1/50, tamanho efectivo máximo 500 |

Parâmetros desconhecidos, escalares repetidos e datas/valores inválidos devolvem
400 antes de consultar a fonte clínica.

Exemplos, enviando sempre `Authorization: Bearer <JWT>`:

```text
/hiv/ad/cd4/summary/indicators/?interval_dates=2026-10-01,2026-10-31
/hiv/ad/cd4/summary/indicators/?interval_dates=2026-10-01,2026-10-31&province=Niassa&disaggregation=true
/hiv/ad/cd4/summary/indicators/?interval_dates=2026-10-01,2026-10-31&province=Niassa&district=Lichinga&facility_type=district&disaggregation=true
/hiv/ad/cd4/patients/by_facility/?interval_dates=2026-10-01,2026-10-31&province=Niassa&district=Lichinga&health_facility=US%20Exemplo&date_basis=analysis&result_type=low&page=1&per_page=50
```

## Datas, resultado e unidade de contagem

- `registered_patients`: exclusivamente **RegisteredDateTime**.
- `tested_patients` e todas as métricas de resultados/qualidade: exclusivamente
  **AnalysisDateTime**, ou **AuthorisedDateTime** quando seleccionado. Não usar
  a data de registo como fallback. Uma data NULL exclui apenas essa população.
- Resultado final: exclusivamente **CD4FinalResult**, confirmado pelo utilizador.
  `CD4Count` e `PoCCD4Count` nunca substituem um resultado final vazio/inválido.
- Pessoa: `EncryptedPatientID` aparado, não vazio, comparação binária sensível
  à capitalização. Sem fallback para nome, RequestID ou outra chave.
- Deduplicação: última linha por pessoa depois dos filtros, ordenada pela data
  da população e por `id`. Na série: última linha por pessoa/mês. IDs repetidos
  no recorte recusam a operação com 500 genérico, pois o DDL não declara PK.
- As populações de registo e teste são independentes: podem ter pessoas,
  geografias e totais diferentes. Não representam uma coorte ligada de pedidos.
  Testes/registos são contagens de pessoas, não de linhas ou ensaios realizados.
- `TRY_CONVERT(decimal(18,4), CD4FinalResult)` após aparar espaços. Disponível:
  numérico >= 0 e sem código/descrição de rejeição. CD4 baixo: disponível < 200.
  Não interpretar automaticamente `<200`, unidades ou outros qualificadores.

| Campo | Base |
| --- | --- |
| `result_available_percent` | 100 × disponíveis / testados |
| `low_cd4_percent` | 100 × baixos / disponíveis |
| `missing_result_patients` | Resultado final NULL/vazio na população de testes |
| `unparsed_result_patients` | Resultado final preenchido mas não convertível |
| `negative_result_patients` | Resultado final numérico negativo |
| `rejected_result_patients` | Código ou descrição de rejeição preenchido |
| `unknown_age_patients` | Idade NULL/negativa na população de testes |

Percentagens arredondadas a duas casas; denominador zero devolve `null`.
Contagens de qualidade podem sobrepor-se. A percentagem de resultados sobre
registos da versão inicial foi substituída: comparar meses de registo e teste
não mede cobertura de uma coorte. Não inferir pedidos de rastreio EPTS,
elegibilidade clínica, tratamento, estado TARV ou seguimento a partir destes exames.

## Modelo e dados identificáveis

O [modelo CD4](../hiv/ad/cd4/models/cd4.py) mapeia **todas as 108 colunas** do DDL
fornecido, tipos e comprimentos, BIT como booleano, CHAR e TINYINT, incluindo o
espaço final em `ControlBeadAbsoluteCount ` e `testingProvinceName`. É uma
Table Core de leitura, fora de `db.metadata/create_all`; IDENTITY não é PK.
Não cria nem altera a tabela clínica.

A resposta de pacientes segue o envelope existente:

```json
{"status":"success","page":1,"per_page":50,"total_count":0,"total_pages":0,"data":[]}
```

Cada linha selecciona a última pessoa na população pedida, depois aplica a
classe do resultado. Os nomes de campos seguem VL/EID: `request_id`, `name`,
`first_name`, `last_name`, `sex`, `age_in_years`, `age_in_days`, `date_of_birth`,
geografia solicitante/código US, laboratório, datas de colheita, recepção,
registo, análise e autorização, `result` (CD4FinalResult), contagens/percentagens
CD3/CD4/PoC, observações e rejeição. Datas são ISO ou NULL. Os restantes campos
mapeados não são expostos automaticamente. Nenhum campo de paciente é devolvido
nos agregados ou gravado nos logs de acesso.

Contas activas e JWT válidos são obrigatórios em cada pedido. No modo legado,
agregados: `ad`/`global`/`Admin`; pacientes: **Admin**. Com enforcement Clerk,
agregados: dashboard `ad`; pacientes: **dashboard `ad` e `patientData=true`**.
`admin=true` não substitui essas capacidades. Serviços não podem consultar AD
nos dois modos. Conta desactivada recusa o mesmo JWT no pedido seguinte.
O cache continua sem AD; pacientes nunca são cacheados. A auditoria comum
regista autor, endpoint, data e quantidade devolvida, sem campos clínicos.

HTTP: 200 sucesso, 400 filtros, 401 conta/token, 403 capacidade, 500 genérico.

## Publicação e validação

1. Confirmar as migrações anteriores de contas/utilização antes da API. Esta
   versão não tem migração nova nem escrita na tabela CD4.
2. Preparar leitura do bind `ad` em `HivAdvancedDisease.dbo.CD4`, incluindo
   `CD4FinalResult`, datas de análise/autorização e nomes das unidades.
3. Adaptar consumidores CD4 ao array de agregados, unidade por nome, datas e
   denominadores novos; a passagem para **3.0.0** sinaliza a quebra de contrato.
4. Validar em teste; integrar em `izi`. O utilizador valida e integra `dev`
   pessoalmente. Reiniciar todos os workers e verificar Swagger/versão e os
   três GET, permissões, paciente autorizado/recusado e conta inactiva.
5. Reconciliar totais num recorte consistente com a equipa. Testes sintéticos
   não certificam paridade Power BI, chaves clínicas nem desempenho em produção.

Os [testes HTTP](../tests/test_cd4_api.py) e
[testes SQL nativos](../tests/test_sqlserver_cd4_api.py) cobrem contrato comum,
coluna final diferente de CD4Count, ausência de fallback, meses de registo,
análise e autorização diferentes, limites inclusivos, deduplicação, geografia,
paginação, auditoria, autorização e bloqueio imediato de JWT. Usam só o alvo
SQL Server 2014 vazio/descartável explicitamente configurado; DDL/dados revertidos.

Os scripts AD-01 são candidatos independentes de cascata e não executados pelos
endpoints. O seu parâmetro de data única não reproduz este contrato corrigido.
Ver [limites do SQL manual](../sql/ad/README.md).

## Evidência desta correcção — 01/12/2026

Suite completa: **3 571 aprovados, 1 ignorado**, em 81,58 segundos; o skip é o
caso EID anterior `tests/hiv/test_eid_summary.py:72`. Gate: **58/58 casos SQL
nativos aprovados**. Após actualizar os destaques Swagger, **100 testes
dirigidos de contrato/Swagger/HTTP CD4 aprovados**. Verificador: **API 3.0.0,
170 operações/170 caminhos, zero problemas**.

SQL Server major 12, compatibilidade 120; inspecção posterior confirmou zero
tabelas de utilizador. Certificado autoassinado aceite apenas no processo de
testes mantendo encriptação, conforme o procedimento de teste anterior; o
ficheiro de ambiente e a confiança do sistema não foram alterados.

### Ficheiros alterados nesta entrega

- [CHANGELOG.md](../CHANGELOG.md)
- [CLAUDE.md](../CLAUDE.md)
- [README.md](../README.md)
- [docs/access-control.md](../docs/access-control.md)
- [docs/ad-dashboard-indicators.md](../docs/ad-dashboard-indicators.md)
- [docs/ad-endpoint-plan.md](../docs/ad-endpoint-plan.md)
- [docs/ad-implementation-plan.md](../docs/ad-implementation-plan.md)
- [docs/api-contract.md](../docs/api-contract.md)
- [docs/cd4-api.md](../docs/cd4-api.md)
- [docs/module-integration.md](../docs/module-integration.md)
- [docs/permissions-rollout.md](../docs/permissions-rollout.md)
- [docs/release-checklist.md](../docs/release-checklist.md)
- [docs/update-plan-2026-11.md](../docs/update-plan-2026-11.md)
- [hiv/ad/cd4/controllers/cd4_summary.py](../hiv/ad/cd4/controllers/cd4_summary.py)
- [hiv/ad/cd4/models/cd4.py](../hiv/ad/cd4/models/cd4.py)
- [hiv/ad/cd4/routes.py](../hiv/ad/cd4/routes.py)
- [hiv/ad/cd4/services/cd4_patients.py](../hiv/ad/cd4/services/cd4_patients.py)
- [hiv/ad/cd4/services/cd4_summary.py](../hiv/ad/cd4/services/cd4_summary.py)
- [hiv/ad/cd4/swagger.py](../hiv/ad/cd4/swagger.py)
- [sql/ad/README.md](../sql/ad/README.md)
- [tests/test_cd4_api.py](../tests/test_cd4_api.py)
- [tests/test_sqlserver_cd4_api.py](../tests/test_sqlserver_cd4_api.py)
- [utilities/api_version.py](../utilities/api_version.py)
- [utilities/swagger.py](../utilities/swagger.py)
