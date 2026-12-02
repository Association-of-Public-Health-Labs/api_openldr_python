# Queries de doenças avançadas — AD-01

Base fornecida: `HivAdvancedDisease`, schema `dbo`, tabelas `CD4`, `TBLam` e
`Cryptococcus`. Alvo: **SQL Server 2014, compatibilidade 120**.

**Actualização de 01/12/2026:** o utilizador confirmou `CD4FinalResult` como
resultado final. Nos endpoints CD4 da API 4.0.0 usa-se exclusivamente essa
coluna, sem fallback. Registos usam `RegisteredDateTime`; resultados usam
`AnalysisDateTime`; validações usam `AuthorisedDateTime`.
A selecção da data pertence ao serviço, não ao request. Estes scripts AD-01
continuam candidatos manuais para cascatas, com uma data configurável comum;
não reproduzem o contrato HTTP corrigido nem são executados pela API. Para
exploração de CD4 seleccionar `@CD4Column = 'CD4FinalResult'`; não interpretar
uma população seleccionada por outra data como contagem de registos.
Ver [contrato CD4 actual](../../docs/cd4-api.md). Não usar estes candidatos
como reconciliação directa dos novos indicadores sem adaptar as populações.

1. Executar manualmente [00_profile_sources.sql](00_profile_sources.sql) para
   verificar schema, cobertura de chaves/datas, repetidos, campos numéricos e
   códigos de resultados/amostras. Não altera tabelas nem devolve identificadores.
2. Rever as saídas localmente com a equipa. Não publicar valores livres,
   frequências pequenas ou resultados que identifiquem pacientes. Confirmar a
   identidade comum entre fontes, unidades, datas, resultados e amostras.
3. Preencher apenas o bloco `CONFIGURATION` de
   [01_laboratory_indicators.sql](01_laboratory_indicators.sql), incluindo os
   mapas exactos. Os valores dos testes são fictícios. O script recusa as
   configurações incompletas por defeito.
4. Executar o script inteiro numa ligação, em ambiente de teste primeiro.
   O intervalo é `[PeriodStart, PeriodEndExclusive)`: para Outubro de 2026,
   `20261001` a `20261101`. Não utilizar `BETWEEN` com o último dia à meia-noite.
5. Comparar com as medidas oficiais usando os mesmos filtros, extracção e
   população. Fechar as decisões do [inventário de indicadores](../../docs/ad-dashboard-indicators.md)
   antes de ligar qualquer query a um serviço ou endpoint.

O segundo script devolve três conjuntos: qualidade dos dados, parâmetros/regras
usados e métricas laboratoriais candidatas. As métricas incluem total, província,
distrito e US (`geography_level`), para o período e por mês. Não somar níveis
geográficos nem meses para obter o total de pessoas distintas. Meses sem
registos não geram linhas; séries contínuas precisarão de calendário no contrato
do serviço. Intervalo vazio de dados devolve um total do período com zero e
percentagens `NULL` quando o denominador é zero.

As fontes são lidas; só são criadas/removidas tabelas temporárias de sessão.
Não há migração, view, procedure, índice ou alteração de dados persistente.
As queries de inventário, verificação de IDs e normalização podem fazer scans
inteiros. Validar plano/volume e momento de execução antes de usar numa base
real. Esta etapa não mediu desempenho em volume de produção nem paridade DAX.
Não se utiliza `NOLOCK`; combinar uma extracção consistente para a comparação.

Os campos de texto CD4 não são convertidos com remoção de unidades ou sinais:
`<200`, vírgulas, qualificadores e códigos precisam de uma regra específica.
Não há fallback entre `CD4Count`, `PoCCD4Count` e `CD4FinalResult`, entre chaves
de pessoa ou entre datas. Não usar `CD4Percentage` como contagem absoluta.

**Limite funcional:** as tabelas laboratoriais não definem pedidos de rastreio
EPTS, subgrupos TARV, elegibilidade TB-LAM, início/saída de seguimento, tratamentos,
coortes de óbitos ou Kaposi. Os indicadores correspondentes permanecem pendentes
da fonte clínica e das fórmulas; uma correspondência laboratorial não os comprova.

## Validação nativa

[test_ad_laboratory_sql.py](../../tests/test_ad_laboratory_sql.py) executa estes
mesmos scripts numa base vazia, descartável e explicitamente configurada pelas
duas variáveis `OPENLDR_DEACTIVATION_SQLSERVER_TEST_*`, reutilizando a recusa de
alvos da aplicação. O teste troca apenas `USE`/guarda da base e a configuração
fictícia; mantém o corpo das queries. DDL e dados sintéticos são revertidos
numa transacção externa, incluindo falhas. O teste nunca descobre `DB_HIV_AD`.

Depois de preparar as variáveis no **processo de teste**, conforme o
[guia SQL Server](../../docs/sqlserver-validation.md), executar:

```powershell
.venv/Scripts/python.exe -m pytest tests/test_ad_laboratory_sql.py -q -rs --tb=short
```

A suite não lê automaticamente o ficheiro `.env`. Sem o alvo explícito os
testes são ignorados, o que **não** constitui validação SQL. Não colocar strings
de ligação em argumentos, relatórios ou commits. Os 25 casos anteriores de
contas/utilização não substituem estes casos AD.
