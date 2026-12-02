# AD-01 — indicadores das dashboards e preparação SQL

Recebido em **01/12/2026**: duas imagens, DDL de `dbo.CD4`, `dbo.TBLam` e
`dbo.Cryptococcus` na base `HivAdvancedDisease`. Os dois URLs enviados são
iguais e abrem o mesmo relatório público do
[Power BI](https://app.powerbi.com/view?r=eyJrIjoiMjZjMTM2MWItODEyZS00MjhiLThiYjctZjYyMjg2OWU3NDU4IiwidCI6ImFkOTY2YWFhLTk0ZmMtNGYwMC1iNmM1LWY5Y2IxZWMzNDQ1NyJ9&pageName=ReportSectioncb22574380489e0b9e57).
Foi possível consultar as páginas **Testagem de DAH** e **C&T de DAH** pela
navegação do relatório. O glossário indicava estar em actualização; as medidas
DAX/SQL não estavam publicadas na página. O relatório indicava actualização em
25/11/2026 às 14:22. Os valores abaixo são referências visuais, não metas a
codificar nas queries nem prova de paridade com as fontes laboratoriais.

Estado original AD-01: SQL laboratorial candidato, sem endpoints publicados
na versão 2.1.5. O utilizador aprovou depois as regras iniciais CD4 em
01/12/2026. AD-02 preparou o acesso em 2.1.6 e AD-03 implementou CD4 em 2.2.0.
A reorganização **4.0.0** publica [relatórios completos CD4 e pacientes protegidos](cd4-api.md),
com datas internas por evento e parâmetros mínimos.
Este inventário conserva a referência
das imagens; ligação EPTS, TB-LAM e CrAg continuam pendentes de fecho.

## Inventário das imagens

Filtros visíveis: província → distrito → unidade sanitária, ano/período,
grupo etário `<15` / `≥15` e, na testagem, subgrupo TARV. Valores visuais para
**Outubro de 2026**, todas as geografias, sem selecção etária/subgrupo.

| ID | Indicador | Valor visual | Fonte e estado |
| --- | --- | ---: | --- |
| AD-T01 | Pessoas com pedido de CD4 de rastreio | 17 394 | Registo de pedidos/população EPTS por confirmar; linhas CD4 são apenas uma aproximação candidata |
| AD-T02 | Pessoas com resultado CD4 disponível | 14 089 | CD4: escolher campo, estado e data; query candidata usa apenas valor absoluto numérico não negativo |
| AD-T03 | Pessoas com CD4 baixo | 2 006 | A cascata mostra `<200 células`; confirmar unidade e todas as regras, incluindo idade |
| AD-T04 | % com resultado CD4 disponível | 81% | Visual compatível com T02/T01; validar medida DAX |
| AD-T05 | % de CD4 baixo | 14% | Visual compatível com T03/T02; validar medida DAX |
| AD-T06 | Elegíveis com resultado TB-LAM | 1 582 | TBLam + elegibilidade clínica + ligação à coorte CD4; query candidata mede apenas correspondências entre pessoas |
| AD-T07 | TB-LAM positivo | 171 | TBLAMResult e/ou LIMSCodedValue: codificação por confirmar; candidata usa mapa explícito TBLAMResult |
| AD-T08 | Cobertura TB-LAM | 79% | Visual compatível com T06/T03; não comprova critério de elegibilidade |
| AD-T09 | Positividade TB-LAM | 11% | Visual compatível com T07/T06; validar categorias do denominador |
| AD-T10 | CD4 baixo com resultado CrAg sérico | 1 623 | Cryptococcus + identificação de soro + ligação CD4; query candidata |
| AD-T11 | CrAg sérico positivo | 63 | CryptoFinalResult e mapa explícito de resultado/soro; query candidata |
| AD-T12 | Cobertura CrAg sérico | 81% | Visual compatível com T10/T03; validar elegibilidade |
| AD-T13 | Positividade CrAg sérico | 4% | Visual compatível com T11/T10; validar denominador |
| AD-T14 | CrAg no LCR registado após CrAg sérico positivo | 14 | Distinguir pedido/registo/resultado e janela; candidata exige resultado binário LCR na mesma pessoa/período |
| AD-T15 | Cobertura LCR | 22% | Visual compatível com T14/T11; validar janela/ordem dos eventos |
| AD-T16 | Iniciaram tratamento preventivo de MCC | 13 | Fonte clínica com indicação, fármaco e data de início; não inferir de Therapy/Remarks |
| AD-T17 | Cobertura tratamento preventivo MCC | 93% | Visual compatível com T16/T14; denominador precisa da fórmula oficial |
| AD-T18 | Iniciaram tratamento de primeira escolha MCC | 3 | Fonte clínica e início efectivo de tratamento |
| AD-T19 | Cobertura tratamento primeira escolha MCC | 23% | Visual compatível com T18/T16; não adoptar a razão sem confirmação |
| AD-C01 | CD4 pedido/disponível/baixo por situação TARV | 4 subgrupos | Activos, início, reinícios, MG HIV+; requer situação clínica na data de referência |
| AD-C02 | Tendência mensal de % CD4 baixo por TARV | 12 meses | Numerador/denominador por mês e subgrupo, não média de percentagens |
| AD-C03 | Pessoas inscritas na coorte de 6 meses | 2 834 | Início do seguimento e definição de maturação/janela da coorte |
| AD-C04 | Óbitos na coorte DAH | 32 | Data de óbito e pertença à coorte; Deceased isolado não fornece data nem coorte |
| AD-C05 | Kaposi diagnosticado com indicação de QT | 5 | Diagnóstico confirmado, indicação e datas clínicas |
| AD-C06 | Kaposi com início de ciclo 1 de QT | 3 | Registo de ciclo, início e ligação ao diagnóstico/indicação |
| AD-C07 | Novos TARV que iniciaram seguimento DAH | 1 644 | Eventos clínicos de início TARV e seguimento |
| AD-C08 | Reinícios TARV que iniciaram seguimento DAH | 439 | Reinício TARV, episódio e início de seguimento |
| AD-C09 | Activos TARV que iniciaram seguimento DAH | 799 | Estado TARV e evento de seguimento |
| AD-C10 | Pessoas que saíram da abordagem DAH | 672 | Data e motivo/definição de saída |
| AD-C11 | Pessoas em seguimento DAH no período | 78 095 | Episódios, entradas/saídas, transferências e estado na data de corte |
| AD-C12 | % de novos casos em seguimento DAH | Por província | Denominador não publicado; não presumir C07/C11 |
| AD-C13 | Tendência mensal de pessoas em seguimento DAH | 12 meses | Saldo/estado mensal clínico; não soma cumulativa de testes |

As razões listadas são **inferências aritméticas** dos cartões, não definições
aprovadas. As cascatas/gráficos reutilizam indicadores: não requerem outra
contagem com regras diferentes. Os totais de pessoas são recalculados sobre a
população; não somar distincts geográficos ou mensais sem prova de exclusividade.
Na própria imagem há províncias com mais resultados disponíveis que pedidos;
logo uma coorte única de pedidos no mesmo período não garante os mesmos totais.

## Contrato da query candidata

Scripts e execução: [SQL AD](../sql/ad/README.md). O inventário usa apenas
as colunas fornecidas; não pressupõe que `RequestID` ou `id` sejam PKs: o DDL
fornecido declara IDENTITY, mas não uma constraint de chave primária/única.

- **Pessoa:** seleccionar `EncryptedPatientID` ou `UNIQUEID`, validado como
  chave comum. Trim, comparação binária sensível à capitalização; chave vazia
  fica fora da coorte e aparece na qualidade. Nunca usar nome, `RequestID`,
  `EPTS` ou `HOSPID` como fallback. Hashes só ligam pessoas se o método/domínio
  for comum às fontes. Cobertura de chaves não comprova essa equivalência.
- **Data:** escolher explicitamente `RegisteredDateTime`, `SpecimenDatetime`
  ou `AuthorisedDateTime`, aplicado a todas as fontes. Sem fallback ou
  conversão de fuso presumida. Intervalo inclusivo no início e exclusivo no fim.
- **Geografia:** campos `Requesting*`, filtros opcionais exactos de província,
  distrito e código US. Outros papéis de unidade (recepção/testagem/LIMS)
  precisam de contrato próprio. Não é uma restrição de autorização geográfica.
- **Etária:** `AgeInYears` na linha; sem recomputar a idade por DOB nem assumir
  data de nascimento para idades desconhecidas. LT15/GE15 excluem NULL/negativas;
  sem filtro estas linhas permanecem na população.
- **Versões:** depois dos filtros, última linha por pessoa/ensaio/tipo de amostra
  no período, e em separado em cada mês. Ordem: data seleccionada DESC, id DESC.
  IDs duplicados recusam a execução. A última linha inválida/rejeitada
  substitui a anterior, sem recuperar silenciosamente um resultado antigo.
- **CD4 (contrato HTTP confirmado):** usar apenas `CD4FinalResult`, sem fallback
  para `CD4Count`/`PoCCD4Count`. Registos por `RegisteredDateTime`; testes por
  `AnalysisDateTime` ou `AuthorisedDateTime`. Os candidatos SQL AD-01 abaixo
  conservam uma data configurável comum e não substituem esse contrato.
  TRY_CONVERT exacto para decimal,
  valor ≥0 e código/descrição de rejeição vazios para disponibilidade candidata.
  Baixo: valor `<200` por defeito, ajustável de forma explícita. Não faz
  diagnóstico de DAH nem resolve critérios pediátricos.
- **Resultados:** mapas exactos, sensíveis à capitalização, de TBLAMResult e
  CryptoFinalResult. Só POSITIVE/NEGATIVE compõem resultados disponíveis;
  INDETERMINATE, INVALID e não mapeados são excluídos, sem serem negativos.
  Validar se o sistema real requer LIMSCodedValue ou estado HL7 adicional.
- **CrAg:** mapear pares HL7SpecimenSourceCode/LIMSSpecimenSourceCode para
  SERUM/CSF/OTHER. Ausência/desconhecimento não significa soro. Não inferir o
  tipo a partir do nome da tabela ou do texto livre.
- **Ligação:** uma linha por pessoa para cada ensaio/tipo evita multiplicar
  contagens por joins de muitos para muitos. A coorte base é CD4; TB-LAM e soro
  são contados apenas no subconjunto numérico baixo; LCR no subconjunto com soro
  positivo. Ligação no mesmo intervalo/mês, **sem impor ordem causal, janela
  após CD4 ou elegibilidade clínica**. Essas decisões continuam pendentes.
- **Saída:** qualidade (antes de data/idade, após geografia), metadados de
  configuração e métricas agregadas com níveis geográficos explícitos.
  Contagens BIGINT, percentagens 0–100 com duas casas; denominador zero → NULL.
  Período sem dados → total zero. Meses vazios não são materializados. Nenhum
  identificador de paciente é devolvido.

`cd4_patients`, `cd4_numeric_result_patients` e `cd4_low_numeric_patients` são as
bases candidatas de T01/T02/T03; `low_cd4_with_lam_result` e
`low_cd4_lam_positive` preparam T06/T07; `low_cd4_with_serum_result` e
`low_cd4_serum_positive` preparam T10/T11; `serum_positive_with_csf_result`
prepara T14 com a diferença registo/resultado explicitada. As sete percentagens
correspondentes são calculadas a partir destas bases. **Estes nomes não devem
ser publicados como indicadores oficiais antes da reconciliação.**

## Dados e decisões ainda necessários

1. Medidas DAX/SQL das páginas e definição dos filtros/subgrupos, datas e
   denominadores. Confirmar se contam pessoas, pedidos, testes ou episódios;
   pedidos e resultados podem pertencer a populações/janelas diferentes.
2. Saídas agregadas do inventário: campo/unidade CD4, códigos e estados,
   espécimes sérico/LCR, duplicados/versionamento e chave comum entre tabelas.
   Identificar se qualificadores como `<200` representam baixo com certeza,
   sem transformar automaticamente qualquer texto em número.
3. Fonte clínica EPTS/Metabase: DDL/views ou SQL oficial e dicionário dos eventos
   de TARV, MG HIV+, elegibilidade, MCC, seguimento, óbitos e Kaposi/QT.
   `EPTS`/`EPTS_DATETIME` não têm semântica documentada neste DDL. `Therapy`,
   `ClinicalInfo`, `Remarks`, ICD10 e `Deceased` não substituem os eventos/datas.
4. Regras de ligação entre laboratório e clínica: identificador/pseudónimo,
   âmbito da unidade, transferências, reentrada, datas, janela entre exames,
   repetidos, maturação da coorte e resultado final de referência.
5. Amostra agregada de referência com extracção e filtros idênticos. Validar
   uma província e um mês primeiro, depois total e tendências. Validar NULL,
   vazio, duplicados e contagens não reconciliadas antes de criar serviços.

Não é possível reproduzir C03–C13 nem T16–T19 de forma correcta a partir de
contagens laboratoriais apenas. As queries clínicas serão acrescentadas após
receber as fontes e fórmulas; a ausência da fonte não deve ser devolvida como zero.

## Sequência de implementação

1. Validar este inventário e executar/avaliar os dois scripts em teste. Fechar
   os contratos T01–T15, começando por CD4 que ancora as cascatas; obter a fonte
   clínica em paralelo, sem publicar regras presumidas.
2. Concluir política de acesso e fixtures de AD-02 no
   [plano AD](ad-implementation-plan.md), incluindo autorização antes de cache.
3. Implementar CD4, depois TB-LAM e CrAg/cascatas, cada conjunto numa branch
   pequena. Modelos apenas dos campos necessários, serviços parametrizados,
   controladores, rotas e Swagger com os contratos aprovados. Endpoints novos
   motivam versão MINOR; atribuir a versão no fecho da entrega.
4. Integrar indicadores clínicos quando a ligação EPTS for validada. Manter os
   demais reports EPTS numa fase própria. Não bloquear as definições clínicas
   de AD até terminar endpoints que delas dependem.

Integração local em `izi` após revisão/testes; `dev` e produção continuam a
depender da validação do utilizador. Os scripts candidatos não são executados
pela API nem fazem parte do arranque/publicação automática.

## Evidência técnica — 01/12/2026

- Testes dirigidos AD: **16 aprovados** em SQL Server 2014 real.
- Suite completa: **3 387 aprovados, 1 ignorado**, em 60,56 segundos. O único
  skip é o caso EID anterior, `tests/hiv/test_eid_summary.py:72`, single-row route.
- Gate: **41 casos SQL nativos executados/aprovados**, incluindo os 25 anteriores
  de contas/utilização e os 16 novos AD; nenhum skip SQL.
- Alvo descartável `OpenLDR_API_test_deactivation_validation`, major **12**,
  compatibilidade **120**. Inspecção posterior confirmou zero tabelas de
  utilizador; dados/DDL sintéticos revertidos.
- Verificador do contrato: **2.1.5, 167 operações/167 caminhos, sem problemas**.
- Links locais e diff verificados; nenhuma credencial incluída nas alterações.

O certificado de teste autoassinado exigiu `TrustServerCertificate=yes` apenas
na string do processo de testes, mantendo encriptação. O ficheiro local `.env`,
configurações de aplicação e trust do sistema não foram alterados.

A evidência comprova execução/limites/coerência das regras candidatas com
fixtures sintéticas. Não comprova correspondência com a população real,
codificação dos resultados, medidas DAX ou desempenho em volume de produção.

Ficheiros desta entrega:

- [Inventário](ad-dashboard-indicators.md), [proposta HTTP](ad-endpoint-plan.md),
  [plano AD](ad-implementation-plan.md) e [integração](module-integration.md).
- [Inventário SQL](../sql/ad/00_profile_sources.sql),
  [query candidata](../sql/ad/01_laboratory_indicators.sql),
  [instruções SQL](../sql/ad/README.md) e
  [testes nativos](../tests/test_ad_laboratory_sql.py).
- [README](../README.md), [entrada AD](../hiv/ad/README.md),
  [changelog](../CHANGELOG.md), [orientações](../CLAUDE.md) e
  [registo de etapas](update-plan-2026-11.md).
