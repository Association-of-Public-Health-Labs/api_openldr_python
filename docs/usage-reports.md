# Relatórios de utilização e auditoria

Regras introduzidas na versão **2.1.2**, preservadas na **2.1.6** e consolidadas
no [contrato público](api-contract.md), conforme o [plano](update-plan-2026-11.md).
Os seis GET exigem uma conta SQL activa e JWT Clerk verificado com
`openldr.admin=true`, nos dois modos de permissões. A autorização precede a
validação dos filtros. Uma conta de serviço não consulta estes relatórios.

Na versão 2.1.6, eventos, filtros e relatórios reconhecem `ad`. A capacidade
AD não concede administração; os seis GET mantêm a exigência `admin=true`.

## Período e filtros

Todos os relatórios exigem `interval_dates=YYYY-MM-DD,YYYY-MM-DD`. Também se
aceita `interval_dates=YYYY-MM-DD&interval_dates=YYYY-MM-DD`. As datas são UTC,
incluindo ambos os dias; a consulta usa início inclusivo e meia-noite seguinte
ao fim como limite exclusivo. Espaços em torno das duas datas são aparados.
Datas compactas, semanas ISO, datas inexistentes e separadores adicionais são inválidos.

O intervalo permitido é `1753-01-01` a `9999-12-30`. As tabelas existentes usam
`DATETIME`, cujo [limite inferior SQL Server é 1753-01-01](https://learn.microsoft.com/en-us/sql/t-sql/data-types/datetime-transact-sql).
O último dia aceite deixa a meia-noite exclusiva representável. O resumo exige
também que o período anterior, de igual duração, comece a partir de 1753-01-01.
Por exemplo, um resumo de `1753-01-01,1753-01-01` devolve 400, antes de consultar eventos.

O máximo por pedido é **366 dias inclusivos**, permitindo um ano bissexto completo.
Alterar por ambiente, após rever a capacidade e as necessidades do dashboard:

```ini
[Usage]
report_max_days = 366
```

`USAGE_REPORT_MAX_DAYS` tem precedência sobre o INI. A configuração Flask com
o mesmo nome prevalece nos testes. Aceita um inteiro positivo; configuração
inválida provoca 500 genérico, sem retirar silenciosamente o limite. O processo
Python não carrega `.env` automaticamente. Em Waitress/NSSM configurar o ambiente
do serviço ou o INI e reiniciar os workers; os exemplos estão em
[.env.example](../.env.example) e [configs.ini.example](../configs/configs.ini.example).

| GET `/usage/…/` | Dashboard opcional | Limite de resultados |
| --- | --- | --- |
| `summary` | `vl`, `eid`, `tb` ou `ad` | Não aceita `limit` |
| `active_users_by_month` | Não aceita; devolve todos, por mês/dashboard | Não aceita `limit` |
| `by_dashboard` | Não aceita; devolve todos, por dashboard | Não aceita `limit` |
| `top_users` | `vl`, `eid`, `tb` ou `ad` | `limit=1..100`, omissão 10 |
| `top_pages` | `vl`, `eid`, `tb` ou `ad` | `limit=1..100`, omissão 5 |
| `patient_access` | `vl`, `eid`, `tb` ou `ad` | Não aceita `limit` |

Nos quatro relatórios filtráveis, omitir `dashboard` consulta todos. Um valor
vazio ou desconhecido é inválido. `dashboard` e `limit` só podem aparecer uma vez;
não são listas. `limit` vazio conserva o default existente, tal como a omissão;
nos rankings, valores não inteiros ou fora de 1–100 são rejeitados. Nos outros
relatórios, fornecer `limit` é erro, mesmo vazio. Filtros não suportados já não
são ignorados silenciosamente. Não se alteram os campos das respostas válidas.

Exemplos com o token de uma conta administrativa de teste:

```http
GET /usage/summary/?interval_dates=2026-11-01,2026-11-30&dashboard=vl
GET /usage/top_pages/?interval_dates=2026-11-01,2026-11-30&limit=5
GET /usage/active_users_by_month/?interval_dates=2026-01-01,2026-11-30
```

Datas invertidas, períodos excessivos e filtros inválidos devolvem HTTP 400
com `status`, `code` e uma mensagem de validação. JWT ausente/inválido ou conta
ausente/inactiva devolve 401; falta de administração devolve 403. Falhas de
consulta devolvem 500 e `An error occurred`, sem SQL nem detalhes internos.

## Totais e processamento

Uma sessão pertence ao par utilizador/dashboard. Começa outra sessão quando
o intervalo entre eventos consecutivos excede **30 minutos**; exactamente 30
mantém a sessão. Os eventos são ordenados por data e ID. O estado atravessa os
lotes de leitura e os utilizadores não se misturam. O resumo conta o período
actual e o imediatamente anterior separadamente, como no contrato existente.
Histórico de contas inactivas/ausentes continua a contribuir para os relatórios
autorizados; não há um filtro por conta activa nas tabelas de eventos.

- Resumo, sessões por dashboard e ranking de utilizadores projectam apenas
  `user_id`, `dashboard` e `occurred_at`, em lotes de **1 000 eventos**. Guardam
  estado por par utilizador/dashboard, sem listas de eventos ou sessões.
- Utilizadores por mês, páginas e acessos a pacientes usam `GROUP BY` e
  contagens na base. O limite das páginas é aplicado depois de contar todos
  os eventos. O ranking de utilizadores calcula todos os totais e selecciona
  os primeiros resultados com desempate por ID.
- Em SQL Server, as chaves de agrupamento preservam distinções de maiúsculas
  e de espaços finais do agrupamento Python anterior: comparação
  [BIN2 por pontos de código](https://learn.microsoft.com/en-us/sql/relational-databases/collations/collation-and-unicode-support/),
  comprimentos de strings e identidade binária no `COUNT(DISTINCT user_id)`.
  Não se altera a collation das tabelas.

Não há truncagem de eventos para satisfazer um limite técnico. A memória das
sessões cresce com os pares de utilizador/dashboard; as respostas sem ranking
crescem com os grupos devolvidos. O limite de dias não é um limite de volume,
e os custos de ordenação, planos SQL e buffers do driver exigem medição no
SQL Server real na Etapa 4. A passagem dos testes SQLite e a compilação T-SQL
não certificam esse desempenho ou a execução em SQL Server 2014.

Não somar directamente utilizadores distintos ou sessões de janelas divididas:
uma conta pode aparecer em várias e uma sessão pode atravessar a fronteira.
Para períodos maiores, usar o máximo configurado após revisão ou conciliar
explicitamente essas fronteiras no consumidor.

## Escritas e privacidade

`POST /usage/events` continua a devolver 204 se a persistência falhar: visitas
não impedem a utilização das dashboards. O registo de acessos a pacientes também
continua a devolver os dados autorizados se falhar a escrita do log. As escritas
falhadas fazem rollback e são sinalizadas a nível ERROR.

`POST /admin/audit` exige a mesma administração e usa o autor do JWT. Uma falha
de gravação faz rollback e devolve 500; não é apresentada como sucesso. O endpoint
regista uma alteração, sem executar a alteração de permissões no Clerk.

Nestes fluxos, os logs de falha conservam a classe da excepção e o dashboard
ou padrão de rota aplicável. Não incluem mensagem da excepção, tracebacks,
SQL, credenciais, parâmetros de consulta ou dados clínicos. O tratamento externo
de falhas do auxiliar de auditoria de pacientes segue a mesma regra. Ver também
o [contrato de privacidade](patient-log-privacy.md).

## Amostra sintética e resultados

[test_usage_report_validation.py](../tests/test_usage_report_validation.py)
compara os seis relatórios com uma implementação de referência, sobre 6 003
eventos não ordenados e uma amostra de acessos. Abrange filtros, dois meses,
empates, identidades com diferenças de caixa/espaço, datas inclusivas e histórico
sem conta activa. Outro caso atravessa um lote de 1 000 eventos e confirma a
fronteira de 30/31 minutos. A execução proíbe `Query.all()` nessa comparação,
para detectar materialização indevida de eventos.

Benchmark reproduzível, apenas com SQLite em memória e dados sintéticos:

```powershell
python -m tools.benchmark_usage_reports --events 100000 --users 200
```

Execução local de 24/11/2026, 100 000 eventos e 200 utilizadores, três dashboards:

| Resumo anual | SELECT | Tempo total | Pico de alocações Python |
| --- | --- | --- | --- |
| Referência anterior, eventos ORM em memória | 2 | 10,0871 s | 152,293 MiB |
| Implementação por lotes | 2 | 1,7049 s | 1,080 MiB |

Resultados idênticos: 200 utilizadores activos, 6 000 sessões, 30 sessões por
utilizador e período anterior vazio. A medição exclui a preparação da amostra,
memória nativa de SQLite/driver e CPU do servidor; inclui consulta, leitura e
processamento Python. É uma execução, sem garantia desses tempos em produção.
O [benchmark](../tools/benchmark_usage_reports.py) nunca abre a configuração SQL
ou Clerk real e limita a amostra a um milhão de eventos.

## Validação e publicação

Em teste, confirmar um mês normal, ano bissexto, exactamente o máximo e um dia
acima, dashboard permitido e desconhecido, ranking com 1/100 e limites inválidos.
Testar o resumo na fronteira inferior e `9999-12-31,9999-12-31`: ambos devolvem
400 quando o período não é representável. Conferir dados conhecidos nos seis
relatórios e o registo/erro de auditoria. Swagger deve mostrar a versão
candidata actual e os limites documentados.

Esta alteração de relatórios não criou migrações. A Etapa 4 aprovou os 25 casos
SQL Server em 01/12/2026; os resultados estão no [guia SQL](sqlserver-validation.md).
As migrações existentes de contas e utilização devem preceder a publicação da
API. Confirmar configuração, índices/planos e consumo sob volume realista no
ambiente descartável, depois publicar e reiniciar os workers. A integração local
segue `fix/usage-report-validation -> izi`; o utilizador valida a API e integra
pessoalmente em `dev` antes de autorizar a etapa seguinte.

Uma reversão conserva schema, eventos e auditoria e usa uma versão que respeite
`is_active`. Regressar a uma versão anterior repõe também os limites e custos
anteriores dos relatórios; rever essa diferença antes da publicação.
