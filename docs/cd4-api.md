# CD4 v1 — primeiros endpoints AD (API 2.2.0)

Regras iniciais aprovadas pelo utilizador em **01/12/2026**, para uma primeira
entrega evolutiva. Dois GET agregados, sem pesquisas individuais:

- `/hiv/ad/cd4/summary/indicators/`: pessoas do período e percentagens.
- `/hiv/ad/cd4/summary/indicators_by_month/`: os mesmos indicadores por mês.

Fonte: `HivAdvancedDisease.dbo.CD4`, pelo bind `ad`/`DB_HIV_AD` existente.
Ambiente SQL Server 2014, compatibilidade 120. As queries de serviço são
parametrizadas e agregam no SQL; não executam os batches manuais de AD-01.

## Definição inicial fechada

| Elemento | Regra CD4 v1 |
| --- | --- |
| População | Pessoas com registo laboratorial na tabela CD4; não representa todos os pedidos de rastreio EPTS |
| Pessoa | `EncryptedPatientID` aparado, não vazio, comparação binária sensível à capitalização; sem fallback para outra chave |
| Data | `RegisteredDateTime`; os dias do cliente são inclusivos, convertidos para fim exclusivo no SQL |
| Resultado | Apenas `CD4Count`, convertido exactamente para decimal; sem fallback para PoCCD4Count/CD4FinalResult |
| Disponível | Valor numérico ≥0, com código e descrição de rejeição vazios |
| Baixo | Resultado disponível `<200`; 200 pertence ao outro grupo |
| Duplicados | Depois de aplicar filtros, última linha por pessoa: data DESC, id DESC |
| Identidade da linha | IDENTITY não é presumido PK; IDs duplicados no recorte recusam o cálculo com 500 genérico |
| Rejeição/qualificadores | Última linha rejeitada ou inválida substitui a anterior; `<200`, unidades e texto não são convertidos removendo sinais |
| Mensal | Última linha de cada pessoa em cada mês; totais do período recalculados à parte |
| Geografia | Campos `RequestingProvinceName`, `RequestingDistrictName`, `RequestingFacilityCode` |
| Idade | `AgeInYears`; sem recalcular DOB; NULL/negativa excluída apenas quando se escolhe grupo etário |

Os campos, a chave e o limiar pertencem à definição do servidor. Não são
parâmetros SQL livres do cliente. Alterar estas regras futuramente exige
rever o contrato e a versão da definição, sem modificar silenciosamente v1.
Os DATETIME da fonte são usados sem conversão de fuso presumida.

## Pedidos

Header `Authorization: Bearer <token>`. Clerk exige capacidade `ad`; modo
legado aceita `ad`, `global`, `Admin`. Serviços não acedem a AD nos dois modos.
A conta SQL tem de existir/estar activa em cada pedido. Não é preciso
`patientData` para estes agregados e não se concede administração por ter AD.

```text
GET /hiv/ad/cd4/summary/indicators/?interval_dates=2026-10-01,2026-10-31
GET /hiv/ad/cd4/summary/indicators_by_month/?interval_dates=2026-01-01,2026-10-31
GET /hiv/ad/cd4/summary/indicators/?interval_dates=2026-10-01,2026-10-31&province=Niassa&age_group=ge15
GET /hiv/ad/cd4/summary/indicators/?interval_dates=2026-10-01,2026-10-31&disaggregation=true&facility_type=district
```

| Filtro | Contrato |
| --- | --- |
| `interval_dates` | Obrigatório: duas datas ISO, separadas por vírgula ou duas ocorrências; 1–366 dias inclusivos, de 1753-01-01 até 9999-12-30 |
| `province`, `district` | Nomes exactos da fonte solicitante; opcionais/repetíveis; valores aparados e duplicados removidos |
| `health_facility` | Um código exacto da US solicitante |
| `facility_type` | `province` (default), `district`, `health_facility` |
| `disaggregation` | `false` (default) para total; `true` para nível geográfico seleccionado |
| `age_group` | Omitido para todas as idades, `lt15` ou `ge15` |

Filtros geográficos são intersecções; combinação sem correspondência devolve
zero/array vazio, não amplia a população. Não há resolução nome→código nem
fallback para unidade de recepção/testagem. Nomes locais não são limitados aos
enums estáticos de outros módulos. Datas/enum inválidos, valores vazios,
parâmetros desconhecidos (`art_status`, `date_basis`, etc.) ou repetição de
filtros singulares devolvem 400 antes de consultar AD. O intervalo é exigido
explicitamente para controlar o recorte inicial e o limite operacional de 366 dias.

## Resposta

Objecto com `data`, `totals`, `meta`. `data` contém o total ou a desagregação;
mensal acrescenta `year` e `month`. `totals` corresponde às pessoas distintas
do período completo, independentemente do número de meses.

| Métrica | Definição |
| --- | --- |
| `registered_patients` | Pessoas com chave válida e pelo menos um registo CD4 no recorte |
| `result_available_patients` | Pessoas cujo último registo tem resultado disponível |
| `low_cd4_patients` | Subconjunto disponível com valor <200 |
| `result_available_percent` | 100 × disponíveis / registados |
| `low_cd4_percent` | 100 × baixos / disponíveis |
| `missing_result_patients` | Último registo com resultado vazio |
| `unparsed_result_patients` | Último registo com texto não vazio não convertível |
| `negative_result_patients` | Último valor numérico negativo, excluído dos disponíveis |
| `rejected_result_patients` | Último registo com rejeição |
| `unknown_age_patients` | Último registo com idade NULL/negativa |

As contagens de qualidade podem sobrepor-se. Percentagens arredondadas a duas
casas; denominador zero → `null`. Contagens vazias → zero. `data` geográfica
vazia → `[]`, com `totals` zero. Meses vazios são preenchidos por calendário;
em desagregação usam-se as geografias presentes no recorte. Não se inventam
unidades para as quais não existe qualquer registo. Meses de fronteira incluem
apenas os dias pedidos.

`meta` expõe `definition_version=ad-cd4-v1`, datas, filtros, nível geográfico,
`unit=patients`, bases da data/resultado e limiar. `meta.quality` apresenta
linhas no recorte, linhas sem chave e versões anteriores descartadas, antes/
depois da deduplicação conforme o nome. Linhas sem data ficam fora do recorte;
a sua cobertura global é inspeccionada no script manual de AD-01.

O total resulta de uma pessoa atribuída à geografia da sua última linha no
recorte seleccionado. Totais de filtros executados separadamente podem
sobrepor pessoas que mudaram de unidade. Não somar meses para obter pessoas do
período nem fazer média simples de percentagens. Nenhuma linha, nome, hash ou
identificador de paciente é devolvido.

HTTP: 200 sucesso, 400 filtros, 401 conta/token, 403 capacidade, 500 genérico
para falha de consulta/fonte. Sem migração nem criação automática de tabela.
Mapeamento Core explícito em `dbo`, sem declarar uma PK inexistente no DDL.
O cache AD continua desligado pelos prefixos comuns; estes pedidos são live.

## Publicação e validação

Configurar o bind AD para a fonte existente e garantir leitura das colunas
projectadas. Confirmar a chave comum, unidades e dados agregados no ambiente
de aceitação. As migrações anteriores de contas/utilização continuam pré-requisito;
2.2.0 não tem migração nova. Reiniciar a API e verificar Swagger/versão e os dois GET.
Não executar `create_all`, adicionar PKs ou alterar a fonte como parte do deploy.

Os testes nativos usam só o alvo vazio e descartável já protegido. Não se
contactou a base clínica real, Clerk ou SMTP. Fixtures comprovam limites,
contagens, geografia, rejeições e publicação/autorização; **não certificam**
paridade com os totais Power BI nem desempenho em volume de produção. Para
comparar períodos/fontes, usar extracção consistente; estas consultas não
representam um snapshot auditado entre todos os pedidos.

Próxima entrega após validar estes endpoints: TB-LAM. Tratamentos, subgrupos
TARV, seguimento/coortes e pedidos clínicos continuam dependentes de EPTS.

## Evidência da entrega — 01/12/2026

- Testes dirigidos novos: **64 aprovados**, incluindo **11 SQL nativos**.
- Suite completa: **3 558 aprovados, 1 ignorado**, em 79,07 segundos. O skip
  é o caso EID anterior `tests/hiv/test_eid_summary.py:72`, single-row route.
- Gate: **54/54 casos SQL nativos** aprovados; nenhum SQL ignorado.
- SQL Server major **12**, compatibilidade **120**, na base explicitamente
  descartável. DDL e dados sintéticos revertidos; nunca se usa `DB_HIV_AD`
  implicitamente como destino de escrita dos testes.
- Contrato: API **2.2.0**, **169 operações/169 caminhos**, sem problemas.

Com as duas variáveis de teste SQL explicitamente preparadas no processo,
conforme o [guia SQL Server](sqlserver-validation.md), pode repetir:

```powershell
python -m pytest tests/test_cd4_api.py tests/test_sqlserver_cd4_api.py -q -rs --tb=short
```

O Python não lê `.env` automaticamente. Sem o alvo explícito, os casos SQL
serão ignorados: isso não constitui validação nativa. Nesta execução o
certificado autoassinado foi aceite apenas na string do processo de testes,
com encriptação mantida; `.env` e configurações reais não foram alterados.
