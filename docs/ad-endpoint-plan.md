# API AD — proposta de endpoints, controladores e serviços

Estado: **duas rotas CD4 implementadas em 2.2.0; restantes rotas propostas**.
O [contrato CD4 v1](cd4-api.md) fecha os campos/nomes/filtros da primeira versão;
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
| 1 | `/hiv/ad/cd4/summary/indicators/` | Pedidos/população, resultado disponível, CD4 baixo e percentagens (T01–T05) | Fechar CD4, datas, unidade de contagem e diferença pedidos/resultados |
| 1 | `/hiv/ad/cd4/summary/indicators_by_month/` | Mesmas bases CD4 por ano/mês | Mesmo contrato, distincts recalculados por mês |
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

Os **dois endpoints CD4** estão implementados após AD-02 e aprovação inicial.
Registar cada conjunto só quando tiver serviço e testes. Séries mensais próprias
TB-LAM/CrAg serão acrescentadas se existir necessidade de consumo confirmada.

## Parâmetros HTTP propostos

Reutilizar [build_common_parser](../utilities/controller_helpers.py), com
validação AD própria, preservando o contrato dos domínios actuais.

| Parâmetro | Proposta para AD |
| --- | --- |
| `interval_dates` | Obrigatório inicialmente, duas datas ISO `YYYY-MM-DD`, lista ou separadas por vírgula como no parser comum; rejeitar inválido/invertido antes da query |
| `province`, `district` | Opcionais, repetíveis; filtros parametrizados com consistência da hierarquia |
| `health_facility` | Código US solicitante; não misturar nome/código |
| `facility_type` | Agregação `province`, `district` ou `health_facility`; validar enum |
| `disaggregation` | Booleano; falso devolve total, verdadeiro devolve o nível geográfico seleccionado com total separado |
| `age_group` | Opcional: `lt15`, `ge15`; omisso inclui idade desconhecida com qualidade explicitada |
| `specimen_type` | No CrAg isolado: `serum` ou `csf`, obrigatório para evitar mistura de amostras |
| `art_status` | Só nas rotas clínicas após confirmar categorias/fonte; rejeitar numa rota que ainda não o suporte |

Proposta: datas do cliente inclusivas; serviço converte o último dia para
início do seguinte e executa SQL com fim exclusivo. Exemplo: cliente
`2026-10-01,2026-10-31`; SQL `20261001`/`20261101`. Confirmar no contrato final
e no Swagger. O script manual já recebe explicitamente fim exclusivo.

Campo de data, chave de pessoa, coluna CD4, limiares e mapas são definições
do **servidor/indicador**. Não expor `AcceptCandidateRules`, SQL, nomes de
tabelas/colunas ou mapas pelo endpoint. Fuso, latência e limites de intervalo
serão fechados com a fonte e testes de volume. Parâmetros não suportados → 400.

## Respostas propostas

Um esquema comum aos novos agregados AD, sem alterar respostas de VL/DPI/TB.
Exemplo **sintético**, dependente do contrato CD4 aprovado:

```json
{
  "data": [{
    "requested_patients": 100,
    "result_available_patients": 80,
    "low_cd4_patients": 20,
    "result_available_percent": 80.0,
    "low_cd4_percent": 25.0
  }],
  "meta": {
    "period_start": "2026-10-01",
    "period_end": "2026-10-31",
    "unit": "patients",
    "geography": "requesting",
    "group_by": "total",
    "definition_version": "ad-cd4-v1"
  }
}
```

`requested_patients` só terá esse nome se a fonte comprovar pedidos. Não
renomear todas as linhas CD4 para pedidos de rastreio. Se só houver resultados
laboratoriais, fechar um contrato desse âmbito e adiar o indicador de pedidos.

Séries acrescentam `year`/`month`; desagregações incluem códigos/nomes da
geografia. Total separado de linhas locais; recalcular distincts entre níveis e
meses. Meses vazios precisam de calendário acordado no serviço. Percentagens
0–100, duas casas e bases presentes quando aplicável; denominador zero → null,
população existente sem eventos → zero. Falta da fonte/regra não significa zero:
o endpoint dependente ainda não é publicado.

Erros: 400 para filtros, 401 para conta/JWT inválido ou inactivo, 403 sem
capacidade AD e 500 genérico para falha inesperada, pela
[pipeline comum](../utilities/controller_helpers.py). Sem SQL, credenciais ou
identificadores de pacientes em respostas/logs de erro.

## Organização da implementação

- **Modelos:** futuros `Cd4Data`, `TbLamData`, `CryptococcusData` nos respectivos
  [pacotes AD](../hiv/ad/), bind `ad`. Confirmar unicidade do `id` antes de o
  declarar identidade ORM: IDENTITY não prova PK no DDL recebido. Mapear campos
  necessários, sem `create_all` na base existente.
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
não cria pesquisas individuais. Verificar conta activa antes de cache/consultas.

Testar 200/400/401/403, inactivação/JWT anterior, isolamento VL/DPI/TB/AD, cache,
vazio/NULL, parâmetros e Swagger. Serviços precisam de referência aprovada e
SQL nativo com fixtures de duplicados, limites e ligações. Reutilizar cálculos
iguais entre totais/séries/cascatas, sem média de taxas.

Primeiros endpoints: MINOR **2.2.0**, com README/Swagger/changelog e nenhuma
migração nova. A preparação de acesso foi 2.1.6 (167 operações); a entrega CD4
passa a 169 operações. O contrato CD4 fechado prevalece sobre os exemplos
iniciais de resposta e nomes propostos acima. Branch
isolada → testes → merge `izi`; utilizador valida e integra depois em `dev`.
