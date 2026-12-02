# API AD — proposta de endpoints, controladores e serviços

Estado: **42 GET CD4 implementados em 4.0.0; restantes ensaios/rotas clínicas propostos**.
O [contrato CD4 corrigido](cd4-api.md) fecha os campos/nomes/filtros da primeira versão;
este documento conserva a proposta para as entregas seguintes. As imagens e o
Power BI são referências para os dados da API. A entrega é backend: SQL,
modelos, serviços, controladores, autorização, testes e documentação Swagger.

Base: [inventário de indicadores e fontes](ad-dashboard-indicators.md),
[plano AD](ad-implementation-plan.md) e [contrato actual](api-contract.md).
Fechar as regras pendentes antes de publicar números como indicadores oficiais.

## Rotas propostas

Método **GET**, respostas JSON agregadas. Os caminhos mantêm a convenção de
domínio, `summary`, underscores e barra final das rotas existentes. Cada
endpoint reúne indicadores relacionados; um gráfico não exige outra rota.

| Ordem | Caminho proposto | Conteúdo | Dependência |
| --- | --- | --- | --- |
| 1 | `/hiv/ad/cd4/summary/indicators/` | Registos, pessoas testadas, resultado disponível, CD4 baixo e percentagens | Implementado; pedidos de rastreio EPTS não inferidos |
| 1 | `/hiv/ad/cd4/summary/indicators_by_month/` | Mesmas bases CD4 por ano/mês | Mesmo contrato, distincts recalculados por mês |
| 1 | `/hiv/ad/cd4/patients/by_facility/` | Pacientes paginados no recorte geográfico/temporal | Implementado; AD + patientData ou Admin legado |
| 2 | `/hiv/ad/tblam/summary/indicators/` | Pessoas com resultado TB-LAM, positivos e positividade do ensaio | Mapa de resultados, estados, pessoas e data; população própria de TB-LAM |
| 3 | `/hiv/ad/crag/summary/indicators/` | Pessoas com resultado, positivos e positividade CrAg, por `specimen_type` | Mapa sérico/LCR e resultados; população própria de CrAg |
| 3 | `/hiv/ad/summary/testing_cascade/` | CD4 → TB-LAM e CD4 → CrAg sérico → LCR (T01–T15) | Chave comum, elegibilidade, janela e denominadores aprovados |
| Clínica | `/hiv/ad/cd4/summary/indicators_by_art_status/` | CD4 por activo/início/reinício/MG HIV+ (C01) | Situação TARV na fonte clínica |
| Clínica | `/hiv/ad/cd4/summary/low_cd4_by_month_by_art_status/` | Bases e % mensal por subgrupo (C02) | Mesma classificação TARV, data e denominador |
| Clínica | `/hiv/ad/summary/mcc_treatment/` | Inícios de tratamento preventivo e de primeira escolha e coberturas (T16–T19) | Eventos, indicações e datas de tratamento |
| Clínica | `/hiv/ad/summary/follow_up/` | Entradas por TARV, saídas, pessoas em seguimento e bases da % novos casos (C07–C12) | Episódios, estados e fórmula do saldo/percentagem |
| Clínica | `/hiv/ad/summary/follow_up_by_month/` | Estado de seguimento por mês (C13) | Mesma regra no corte mensal |
| Clínica | `/hiv/ad/summary/outcomes_cohort/` | Inscritos/óbitos aos 6 meses e Kaposi com indicação/início de QT (C03–C06) | Contrato de coorte e fontes clínicas; confirmar se Kaposi usa a mesma coorte |

Os ensaios isolados têm populações próprias. Os respectivos totais não
substituem os subconjuntos da cascata. A query SQL candidata actual prepara a
cascata e CD4; os serviços isolados TB-LAM/CrAg precisarão de queries próprias
quando fechar o contrato do ensaio.

Os relatórios CD4 de **sumário, unidades e laboratórios**, com distribuições e
três populações de pacientes protegidos, estão implementados. O
[contrato CD4](cd4-api.md) lista os 42 GET, datas internas e unidades de contagem.
Registar cada conjunto só quando tiver serviço e testes. Séries mensais próprias
TB-LAM/CrAg serão acrescentadas se existir necessidade de consumo confirmada.

## Parâmetros HTTP propostos

Reutilizar [build_common_parser](../utilities/controller_helpers.py), com
validação AD própria, preservando o contrato dos domínios actuais.

| Parâmetro | Proposta para AD |
| --- | --- |
| `interval_dates` | Opcional (janela comum de 12 meses); quando indicado, duas datas ISO `YYYY-MM-DD`, lista ou separadas por vírgula como no parser comum; rejeitar inválido/invertido antes da query |
| `province`, `district` | Opcionais, repetíveis; filtros parametrizados com consistência da hierarquia |
| `health_facility` | Nome exacto de RequestingFacilityName, como nos outros módulos |
| `lab_code` | Código(s) do laboratório, só em `laboratories` |
| `specimen_type` | No CrAg isolado: `serum` ou `csf`, obrigatório para evitar mistura de amostras |
| `art_status` | Só nas rotas clínicas após confirmar categorias/fonte; rejeitar numa rota que ainda não o suporte |

Proposta: datas do cliente inclusivas; serviço converte o último dia para
início do seguinte e executa SQL com fim exclusivo. Exemplo: cliente
`2026-10-01,2026-10-31`; SQL `20261001`/`20261101`. Confirmar no contrato final
e no Swagger. O script manual já recebe explicitamente fim exclusivo.

CD4 4.0.0 aceita apenas intervalo/localização, mais código de laboratório
quando aplicável. Sem província, devolver todas as províncias da fonte,
incluindo locais sem eventos no intervalo. Campos vazios são ausência de filtro.
A selecção de província/distrito determina o nível nas páginas de unidades;
o sumário de amostras permanece por província, e laboratórios por código/nome.
Não há `date_basis`, `test_date_basis`, `facility_type`, `disaggregation` ou
`age_group` nos requests CD4. Idade/sexo/amostra são relatórios próprios.

Campo de data, chave de pessoa, coluna CD4, limiares e mapas são definições
do **servidor/indicador**. Não expor `AcceptCandidateRules`, SQL, nomes de
tabelas/colunas ou mapas pelo endpoint. Fuso, latência e limites de intervalo
serão fechados com a fonte e testes de volume. Parâmetros não suportados → 400.

## Respostas

O [contrato CD4 corrigido](cd4-api.md) prevalece: array de agregados com
`requesting_facility`, província por defeito e drill-down para distrito/US.
Pacientes usam o envelope paginado comum. O envelope inicial `data/meta/totals`
foi retirado. Registos: `RegisteredDateTime`; testes: `AnalysisDateTime` ou
`AuthorisedDateTime` em relatórios distintos, sem selector público;
resultado final: `CD4FinalResult`, sem fallback. Os relatórios de registos
contam linhas; os sumários de utentes distintos são separados. CD4 baixo usa
células/mm³, não cópias/ml nem positividade.

Séries acrescentam `year`/`month`; nunca somar pessoas entre meses para obter
distincts do período. Percentagens com duas casas, denominador zero → null.
Disponíveis/testados e baixos/disponíveis são bases da mesma população de
testes. Não inferir pedidos EPTS ou cobertura de uma coorte a partir da razão
entre registos e testes de datas diferentes. As rotas futuras devem conservar
as estruturas comuns e fechar o seu próprio contrato antes da publicação.

Erros: 400 para filtros, 401 para conta/JWT inválido ou inactivo, 403 sem
capacidade AD e 500 genérico para falha inesperada, pela
[pipeline comum](../utilities/controller_helpers.py). Sem SQL, credenciais ou
identificadores de pacientes em respostas/logs de erro.

## Organização da implementação

- **Modelos:** CD4 usa a Table Core completa de 108 colunas; futuros
  `TbLamData`/`CryptococcusData` nos respectivos [pacotes AD](../hiv/ad/), bind
  `ad`. Confirmar unicidade do `id` antes de declarar identidade ORM: IDENTITY
  não prova PK no DDL recebido. Sem `create_all` na base existente.
- **Serviços por ensaio:** parsing/validação AD, queries parametrizadas,
  classificação, deduplicação e agregação. Traduzir a lógica SQL aprovada para
  consultas de serviço. Não executar batches manuais com `USE`/`GO` pelo
  endpoint nem carregar todos os pacientes em Python para depois agregar.
- **Serviço de cascata:** AD transversal, deduplicando antes dos joins; sem
  chamadas HTTP aos próprios endpoints nem multiplicação de linhas entre exames.
- **Controladores:** classes `Resource` com
  [run_reporting_endpoint](../utilities/controller_helpers.py); Swagger por
  método com filtros, regras, respostas e exemplos sintéticos.
- **Rotas:** futuros registos por ensaio e agregador `hiv/ad/routes.py`, incluído
  uma vez no [registo partilhado](../utilities/route_registry.py). Registar só
  controladores com serviço, contrato e testes completos.

## Acesso, testes e publicação

AD-02, implementada na versão 2.1.6, prepara modo legado `ad`/`global`/`Admin`
para agregados e capacidade Clerk `ad` explícita. Serviços sem AD
até decisão explícita. Preservar regras de administração/pacientes; esta entrega
inclui pesquisa paginada por unidade com autorização de pacientes. Verificar conta activa antes de cache/consultas.

Testar 200/400/401/403, inactivação/JWT anterior, isolamento VL/DPI/TB/AD, cache,
vazio/NULL, parâmetros e Swagger. Serviços precisam de referência aprovada e
SQL nativo com fixtures de duplicados, limites e ligações. Reutilizar cálculos
iguais entre totais/séries/cascatas, sem média de taxas.

Primeiros endpoints: MINOR **2.2.0**, com README/Swagger/changelog e nenhuma
migração nova. A preparação de acesso foi 2.1.6 (167 operações); a entrega CD4
passou a 169 operações. A correcção 3.0.0 acrescenta pacientes
e passou a 170, substituindo o envelope CD4, resultado e datas iniciais.
A reorganização **4.0.0** acrescenta 39 GET e passa a **209 operações**:
42 CD4, com parâmetros mínimos e datas pertencentes aos serviços. Os
contratos VL/EID/TB não mudam. O contrato CD4 fechado prevalece sobre os exemplos
iniciais de resposta e nomes propostos acima. Branch
isolada → testes → merge `izi`; utilizador valida e integra depois em `dev`.
