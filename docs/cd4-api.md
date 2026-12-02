# CD4 — relatórios no padrão dos módulos em produção (API 5.0.0)

Na API 5.0.0, os dois relatórios `rejection_reasons/` passam a agrupar por
família e conservar os pares originais em `source_reasons`; os campos antigos
têm valores representativos. Ver [mapa, compatibilidade e validação](cd4-rejection-groups.md).
Os restantes contratos CD4 4.0.0 e os [relatórios VL 4.1.0](vl-test-dimensions.md)
mantêm-se. A evidência histórica abaixo corresponde à entrega CD4 4.0.0.

A API CD4 passa a usar as áreas `summary`, `facilities`, `laboratories` e
`patients`, como VL/DPI/TB. Esta entrega substitui a selecção pública da data
por relatórios com uma regra temporal fixa. O cliente indica o intervalo e a
localização, sem escolher colunas SQL. A fonte continua a ser
`HivAdvancedDisease.dbo.CD4`, bind `ad`, com o modelo completo de 108 colunas.

## Requests mínimos

| Área | Parâmetros aceites |
| --- | --- |
| `summary`, `facilities` | `interval_dates`, `province`, `district`, `health_facility` |
| `laboratories` | Os quatro anteriores e `lab_code` |
| `patients` | Os quatro de localização/datas, `page`, `per_page`, `result_type` |

`interval_dates` recebe início/fim ISO, CSV ou dois valores repetidos, como nos
outros módulos. Ambos os dias são inclusivos; omissão usa a janela comum dos
últimos 12 meses. Limite: 367 dias inclusivos, para acomodar anos bissextos;
datas SQL datetime entre 1753-01-01 e 9999-12-30. Os serviços usam um intervalo
com fim exclusivo no dia seguinte, preservando todo o último dia.

`province` e `district` aceitam nomes repetidos ou CSV. Valores vazios/contendo
só espaços são ignorados: **nenhuma província seleccionada significa todas as
províncias da fonte**, não uma resposta nacional única nem um erro de filtro.
`health_facility` é o nome da unidade, não o código. `lab_code` selecciona o
código de TestingFacilityCode; vazio significa todos os laboratórios.

Retirados dos requests CD4: `date_basis`, `test_date_basis`, `facility_type`,
`disaggregation` e `age_group`. Esses parâmetros dão 400, em vez de serem
silenciosamente ignorados. As distribuições por idade são relatórios próprios.
Os contratos dos restantes módulos não foram alterados.

## Agrupamento e drill-down

- Sumário de amostras: array por província solicitante, mesmo sem filtro.
- `facilities` e os sumários de utentes `indicators`: sem localização, província;
  com província, distritos; com distrito ou unidade, unidades sanitárias.
  Os filtros são combinados por intersecção.
- `laboratories`: array por código e nome de laboratório. Província/distrito/
  unidade usam os campos **Testing**, como nos serviços de laboratório VL.
  Os outros relatórios usam **Requesting**.
- Totais e séries incluem também os locais existentes na fonte, mas sem eventos
  no intervalo, com contagens zero. Não é uma lista administrativa fabricada:
  uma província nunca presente na fonte não pode ser descoberta por CD4.
- Nas distribuições, um local sem eventos recebe uma linha zero com categoria
  `Unknown`. Nos motivos de rejeição, essa linha zero não representa uma rejeição.
- Geografia vazia na fonte aparece como `Unknown`; não se atribui uma localização.
  Fonte completamente vazia devolve `[]`.

Respostas seguem o padrão existente: arrays com `requesting_facility` ou
`testing_facility`, contagens, `start_date` e `end_date`. Laboratórios incluem
`testing_facility_code`; coordenadas geográficas até ao nível escolhido também
são devolvidas. Séries acrescentam `year`/`month`, ordenados numericamente, e
preenchem meses sem eventos por local.

## Relatórios disponíveis e datas internas

Os caminhos abaixo usam o prefixo `/hiv/ad/cd4/`.

| Sufixo do relatório | Áreas | Data fixa | Indicadores |
| --- | --- | --- | --- |
| `registered_samples/` | summary, facilities, laboratories | RegisteredDateTime | `total`, `registered`, `rejected`, `rejection_percent` |
| `registered_samples_by_month/` | mesmas | RegisteredDateTime | Mesmas bases por mês/local |
| `tested_samples/` | mesmas | AnalysisDateTime | `total`, `tested`, resultado disponível, baixo/não baixo, rejeitado, vazio/inválido |
| `tested_samples_by_month/` | mesmas | AnalysisDateTime | Mesmas bases por mês/local |
| `validated_samples/` | mesmas | AuthorisedDateTime | `total`, `validated`, classes de resultado e percentagens |
| `validated_samples_by_month/` | mesmas | AuthorisedDateTime | Mesmas bases por mês/local |
| `rejected_samples/` | mesmas | RegisteredDateTime | `total`/`rejected`, base `registered` e taxa de rejeição |
| `rejected_samples_by_month/` | mesmas | RegisteredDateTime | Mesmas bases por mês/local |
| `tested_samples_by_gender/` | facilities, laboratories | AnalysisDateTime | Classes de resultado por sexo, com valores desconhecidos preservados |
| `tested_samples_by_age/` | mesmas | AnalysisDateTime | Faixas 0–14, 15–24, 25–34, 35–49, 50+, Unknown |
| `tested_samples_by_specimen_type/` | mesmas | AnalysisDateTime | Descrição/código LIMS e código HL7 da amostra, sem mapa presumido |
| `tested_samples_by_cd4_range/` | mesmas | AnalysisDateTime | 0–99, 100–199, 200–349, 350–499, 500+, Unavailable |
| `rejection_reasons/` | mesmas | RegisteredDateTime | Contagem por família; pares originais em source_reasons |
| `tat/` | mesmas | AuthorisedDateTime | Tempos médios entre colheita, recepção, registo, análise e validação |
| `low_cd4_by_province/` | summary | AnalysisDateTime | Distribuição geográfica para mapa, com bases e percentagem CD4 baixo |

São **37 relatórios de registos laboratoriais**, dois sumários de utentes
distintos e três populações protegidas de pacientes: **42 GET CD4**.

`rejection_percent = 100 × rejected / registered`, sempre na população de
registo do próprio pedido, não sobre análises de outra janela. Para os
relatórios de análise/validação: `result_available_percent = 100 ×
result_available / total`; `low_cd4_percent = 100 × low_cd4 / result_available`.
Denominador zero dá `null`; percentagens com duas casas.

`total_not_null` e `total_null` avaliam o preenchimento de CD4FinalResult, não
aprovam o resultado. `result_available` exige valor numérico >=0 e ausência de
rejeição; `invalid_result` conta texto não convertível ou valor negativo.
`not_low_cd4` usa valores disponíveis >=200. Estas bases não se somam todas:
por exemplo, rejeição pode coexistir com campo de resultado preenchido.

TAT usa registos validados no intervalo. Cada etapa só inclui pares não NULL e
cronológicos, com média de `DATEDIFF(day)` — limites de dia de calendário,
não duração exacta em horas. Cada média tem um campo `_count` com o seu
próprio denominador. Sem pares válidos, a média é NULL; não transformar datas
inválidas em duração zero. Os registos de dias diferentes não são uma coorte
clínica EPTS.

O relatório para mapa devolve província/contagens/taxa. Não há coordenadas no
DDL CD4; o consumidor pode associar os nomes aos limites geográficos ou aos
dicionários existentes. A API não inventa latitude/longitude nem cria uma UI.

## Fonte do resultado, unidades e contagens

**CD4FinalResult é a única fonte do resultado final**, confirmada pelo
utilizador. Sem fallback para CD4Count/PoCCD4Count. Usa conversão SQL Server
`TRY_CONVERT(decimal(18,4))`; não remove qualificadores nem converte `<200`
automaticamente em valor numérico.

O limiar operacional já aprovado permanece **<200 células/mm³**. CD4 é uma
contagem de células, não cópias/ml; não é supressão virológica ou positividade.
Ver a [referência de unidades CD4 da OMS](https://www.who.int/teams/global-hiv-hepatitis-and-stis-programmes/hiv/treatment/advanced-hiv-disease/).
Estes relatórios são laboratoriais e não implementam uma classificação clínica
completa de doença avançada por idade/estádio ou substituem protocolos clínicos.

Os relatórios novos de amostras seguem o padrão VL: **COUNT de linhas da
fonte**. Não se presume que uma linha equivale a uma amostra física única:
repetições/versões existentes na origem contam como registos. Não é contagem
de pessoas, pedidos EPTS ou colheitas únicas. As queries são agrupamentos SQL
simples, sem carregar linhas individuais para agregar em Python.

Os dois caminhos existentes de utentes distintos continuam separados:

- `summary/indicators/`: registos por RegisteredDateTime e resultados por
  AnalysisDateTime, cada população com a sua última linha por pessoa.
- `summary/indicators_by_month/`: mesma regra, última pessoa/mês. Não somar
  meses para obter utentes distintos do período.

Estes sumários usam EncryptedPatientID aparado, não vazio e comparação binária;
sem fallback de identidade. Ordenação de versões por data/`id`; IDs repetidos
no recorte são recusados. Mantêm campos `registered_patients`, `tested_patients`,
`result_available_patients`, `low_cd4_patients`, qualidade e percentagens. O
sumário de registos pode ultrapassar o de pessoas: são unidades diferentes.
Nenhum parâmetro permite escolher a data dessas populações.

## Pacientes autorizados

| GET | Data interna |
| --- | --- |
| `patients/by_facility/` | RegisteredDateTime |
| `patients/tested_by_facility/` | AnalysisDateTime |
| `patients/validated_by_facility/` | AuthorisedDateTime |

Mantêm a última pessoa no recorte e o envelope comum
`status/page/per_page/total_count/total_pages/data`. `page=1`, `per_page=50`,
limite 500. O filtro opcional `result_type` aplica-se depois da escolha da
última linha: available, low, missing, unparsed, negative, rejected.

O modelo completo não expõe automaticamente todas as colunas. As páginas
seleccionam os campos clínicos já documentados no Swagger (nome, idade, sexo,
resultados, datas, geografia e rejeição). Resultados agregados não incluem
identificadores. A auditoria comum regista autor, endpoint, data e quantidade,
sem campos clínicos ou query string.

Conta SQL activa e JWT válido em cada pedido. Legado: ad/global/Admin para
agregados, Admin para pacientes. Clerk enforcement: dashboard ad para agregados,
ad + patientData=true para pacientes. admin=true não substitui essas concessões.
Serviços não acedem a AD. Não há cache AD/pacientes; JWT anterior à desactivação
é recusado no pedido seguinte. HTTP 200/400/401/403/500 segue o pipeline comum.

## Exemplos

Todos os pedidos de dados usam `Authorization: Bearer <JWT>`.

```text
/hiv/ad/cd4/facilities/registered_samples/?interval_dates=2026-10-01,2026-10-31
/hiv/ad/cd4/facilities/tested_samples/?interval_dates=2026-10-01,2026-10-31&province=Niassa
/hiv/ad/cd4/facilities/validated_samples/?interval_dates=2026-10-01,2026-10-31&province=Niassa&district=Lichinga
/hiv/ad/cd4/laboratories/tested_samples/?interval_dates=2026-10-01,2026-10-31&lab_code=LAB1
/hiv/ad/cd4/summary/low_cd4_by_province/?interval_dates=2026-10-01,2026-10-31
/hiv/ad/cd4/patients/tested_by_facility/?interval_dates=2026-10-01,2026-10-31&health_facility=US%20Exemplo&result_type=low&per_page=50
```

Sem província, um relatório de análise pode devolver:

```json
[
  {"province":"Niassa","requesting_facility":"Niassa","total":10,"tested":10,"result_available":8,"low_cd4":2,"low_cd4_percent":25.0,"start_date":"2026-10-01","end_date":"2026-10-31"},
  {"province":"Maputo","requesting_facility":"Maputo","total":0,"tested":0,"result_available":0,"low_cd4":0,"low_cd4_percent":null,"start_date":"2026-10-01","end_date":"2026-10-31"}
]
```

Exemplo abreviado: o Swagger contém todos os campos devolvidos. A linha Maputo
significa que a província existe na fonte, mas não teve análises no intervalo.

## Publicação e próximos indicadores

4.0.0 sinaliza uma quebra apenas no contrato CD4: retirar selectores antigos
dos consumidores, usar o endpoint correspondente ao evento e deixar o serviço
gerir a data. Preparar bind AD/leitura das colunas existentes, validar em teste,
merge local em izi. O utilizador integra dev pessoalmente após aceitação.
Reiniciar todos os workers e confirmar versão/host no Swagger.

Não há migração nova nem alteração da tabela clínica. As migrações anteriores
de contas/utilização devem continuar aplicadas antes da API. Não executar
create_all sobre a fonte. Os scripts SQL AD-01 são candidatos manuais de
cascata e não são executados por estes endpoints.

Os mesmos padrões permitem TB-LAM/CrAg com positividade real, depois de aprovar
mapas de resultados/amostras. TARV, elegibilidade, tratamento, seguimento,
coortes/óbitos e Kaposi continuam dependentes das fontes clínicas EPTS. Como
melhorias seguintes de CD4 podem ser definidos TAT versus metas, taxas de
repetição por pedido e cobertura por unidade; exigem fechar os respectivos
denominadores antes de publicar percentagens.

Os testes usam dados sintéticos e um alvo SQL Server 2014 explicitamente
vazio/descartável, com rollback. Validam a execução e o contrato, não paridade
Power BI ou desempenho/planos de execução em volume de produção. A enumeração
de locais lê coordenadas agregadas da fonte fora do intervalo para preencher
zeros; avaliar índices/plano nessa fonte real antes de publicação.

## Evidência de validação — 02/12/2026

- Testes dirigidos CD4: **161 aprovados**, incluindo **56 SQL nativos**.
- Suite completa: **3 655 aprovados, um ignorado**, em **107,06 segundos**.
  Skip anterior: `tests/hiv/test_eid_summary.py:72`, single-row route.
- Gate: **99/99 casos SQL nativos aprovados**; nenhum caso SQL ignorado.
- Contrato: **API 4.0.0, 209 operações/209 caminhos, sem problemas**.
- SQL Server major **12**, compatibilidade **120**. Alvo explicitamente
  descartável; inspecção posterior confirmou zero tabelas de utilizador.
- Dados/DDL revertidos; nenhuma alteração de credenciais/ambiente ou concessão
  real. Sem migração nova. Não se mediu desempenho em volume real ou paridade DAX.

A publicação continua a ser migrações anteriores → API → reinício → validação
funcional em izi → integração pessoal do utilizador em dev.

### Ficheiros alterados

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
- [hiv/ad/cd4/controllers/cd4_args.py](../hiv/ad/cd4/controllers/cd4_args.py)
- [hiv/ad/cd4/controllers/cd4_controller_facilities.py](../hiv/ad/cd4/controllers/cd4_controller_facilities.py)
- [hiv/ad/cd4/controllers/cd4_controller_laboratory.py](../hiv/ad/cd4/controllers/cd4_controller_laboratory.py)
- [hiv/ad/cd4/controllers/cd4_controller_summary.py](../hiv/ad/cd4/controllers/cd4_controller_summary.py)
- [hiv/ad/cd4/controllers/cd4_summary.py](../hiv/ad/cd4/controllers/cd4_summary.py)
- [hiv/ad/cd4/routes.py](../hiv/ad/cd4/routes.py)
- [hiv/ad/cd4/services/cd4_common.py](../hiv/ad/cd4/services/cd4_common.py)
- [hiv/ad/cd4/services/cd4_patients.py](../hiv/ad/cd4/services/cd4_patients.py)
- [hiv/ad/cd4/services/cd4_reporting.py](../hiv/ad/cd4/services/cd4_reporting.py)
- [hiv/ad/cd4/services/cd4_services_facilities.py](../hiv/ad/cd4/services/cd4_services_facilities.py)
- [hiv/ad/cd4/services/cd4_services_laboratory.py](../hiv/ad/cd4/services/cd4_services_laboratory.py)
- [hiv/ad/cd4/services/cd4_services_summary.py](../hiv/ad/cd4/services/cd4_services_summary.py)
- [hiv/ad/cd4/services/cd4_summary.py](../hiv/ad/cd4/services/cd4_summary.py)
- [hiv/ad/cd4/swagger.py](../hiv/ad/cd4/swagger.py)
- [sql/ad/README.md](../sql/ad/README.md)
- [tests/test_cd4_api.py](../tests/test_cd4_api.py)
- [tests/test_cd4_reporting.py](../tests/test_cd4_reporting.py)
- [tests/test_sqlserver_cd4_api.py](../tests/test_sqlserver_cd4_api.py)
- [tests/test_sqlserver_cd4_reporting.py](../tests/test_sqlserver_cd4_reporting.py)
- [utilities/api_version.py](../utilities/api_version.py)
- [utilities/swagger.py](../utilities/swagger.py)
