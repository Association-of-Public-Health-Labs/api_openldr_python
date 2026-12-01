# Validação SQL Server 2014 — Etapa 4

Etapa executada na branch isolada `test/sqlserver-auth-usage`, a partir de `izi`
em `eb5cc6b`, depois actualizada com `izi` em `f013a4c`. Em **01/12/2026**, todos
os **25 casos SQL reais** foram aprovados numa base SQL Server 2014, major 12,
compatibilidade 120. A versão passa para **2.1.3**. A validação pessoal da API
e a integração em `dev` continuam a cargo do utilizador, conforme o
[plano](update-plan-2026-11.md). As configurações locais do utilizador foram
preservadas: Swagger em localhost e modo debug na execução directa.

A Etapa 5 voltou a executar a suite na versão **2.1.4**: **3 345 aprovados e
1 ignorado**, com os mesmos **25 casos SQL reais aprovados** e base vazia no
final. Os resultados dessa consolidação estão no [fecho da Etapa 5](update-plan-2026-11.md).
As medições seguintes da Etapa 4 mantêm a sua versão/data de referência.

## Ambiente necessário

Usar uma instância **SQL Server 2014**, major 12, e uma base **vazia e descartável**,
com compatibilidade **120**. O nome deve começar por `OpenLDR_API_test_deactivation_`,
seguido por 1–64 letras ASCII, dígitos ou underscores. Não usar `Utils`, bases
clínicas ou qualquer base com tabelas de utilizador existentes.

São necessárias as duas variáveis no processo de teste:

- `OPENLDR_DEACTIVATION_SQLSERVER_TEST_DATABASE`: nome exacto da base descartável.
- `OPENLDR_DEACTIVATION_SQLSERVER_TEST_CONNECTION_STRING`: ligação ODBC que
  seleccione exactamente essa base, entregue pela configuração segura do ambiente.

O executor não procura passwords no INI da aplicação nem usa os binds clínicos.
Uma configuração parcial é erro. Não colocar a ligação real em commits, linhas
de comando, inventários partilhados ou conversas; o código lê-a do ambiente.
O exemplo [.env.example](../.env.example) declara apenas os nomes, sem valores.
O Python não carrega `.env` automaticamente.

Se guardar as duas variáveis num `.env` local ignorado pelo Git, carregá-las
explicitamente no processo de teste. Importar apenas essas duas chaves; o
ensaio não deve importar a configuração de produção nem imprimir a ligação.
Neste ensaio foi feito esse carregamento, sem instalar dependências adicionais
nem alterar o ficheiro local.

O driver usado foi `ODBC Driver 18 for SQL Server`. A ligação original tinha
`Encrypt=yes;TrustServerCertificate=no` e recusou o certificado por não confiar
na autoridade emissora. Apenas no processo deste ensaio foi usado
`Encrypt=yes;TrustServerCertificate=yes`, conservando a encriptação e aceitando
o certificado do alvo descartável. O `.env`, as definições da API e a confiança
global do sistema não foram alterados. Uma ligação com verificação de
certificado exige um certificado e uma autoridade confiáveis no cliente.

O login de teste precisa de criar/alterar tabelas, índices, defaults e foreign
keys nessa base e de consultar metadados e planos (`SHOWPLAN`). Uma conta com
permissões equivalentes a proprietário **apenas da base descartável** permite
esse ensaio. O harness não cria a base nem concede permissões automaticamente.
Não são necessários `KILL`, controlo de sessões de terceiros ou acessos clínicos.

## Executar a etapa

Na raiz da worktree desta branch, com o ambiente seguro carregado:

```powershell
$env:OPENLDR_DEACTIVATION_SQLSERVER_TEST_DATABASE = 'OpenLDR_API_test_deactivation_validation'
# A variável de ligação deve já estar configurada no mesmo processo.
python -m tools.validate_sqlserver_stage
```

O [executor](../tools/validate_sqlserver_stage.py) verifica base, versão,
compatibilidade e ausência de tabelas antes de iniciar os testes. Recusa outra
base sem executar DDL. O alvo é confirmado novamente pelas fixtures.

| Saída | Interpretação |
| --- | --- |
| 0 | Todos os casos SQL seleccionados foram efectivamente executados e aprovados |
| 1 | Falha de teste, caso SQL ignorado/desmarcado, ou nenhuma integração executada |
| 2 | Configuração ausente/parcial, ligação indisponível ou alvo recusado |

O executor corre os 14 casos de migração de contas e os 11 casos novos de
contas/utilização. Também executa os contratos estáticos do módulo de migração.
Não aceitar um `pytest` com saída 0 e casos SQL ignorados como certificação:
o executor tem uma verificação adicional contra esse falso sucesso.

Depois da aprovação SQL, executar a suite completa no mesmo checkout:

```powershell
python -m pytest -q -rs
```

Uma execução num SQL Server mais recente com compatibilidade 120 não comprova
SQL Server 2014; o executor da etapa recusa essa substituição. O harness antigo
de migração isolada continua a aceitar versões posteriores para ensaios próprios,
sem lhes atribuir a certificação desta etapa.

## Cobertura preparada

Os [casos de contas existentes](../tests/test_user_deactivation_migration.py)
testam backfill de `is_active`, default, chave Unicode, reaplicação com conta
inactiva, `updated_at`/histórico e rejeição de schemas e bases inesperados.

Os [casos de integração novos](../tests/test_sqlserver_auth_usage.py) cobrem:

- Login local no modo anterior, login de serviço, JWT Clerk nos dois modos,
  remoção por Admin ou webhook assinado, repetição sem nova data/auditoria,
  bloqueio dos JWT anteriores e conta activa de controlo. Incluem FK de histórico
  e reaplicação das duas migrações depois da desactivação.
- Seis relatórios HTTP com parâmetros reais e consultas SQL Server, incluindo
  Unicode português, distinções de caixa/espaços finais, sessões de 30/31 minutos
  e continuidade entre lotes. Os resultados são comparados com a referência
  existente. Histórico de contas não activas continua incluído nos relatórios.
- INSERT sem timestamps, defaults UTC, identidades, preservação dos três tipos
  de evento na reaplicação e recusa transaccional de alterações de coluna,
  default, índice e base.
- Recuperação de leitura com duas tentativas no máximo: fecha-se apenas uma
  ligação de prova própria, o teste assinala a invalidação ao SQLAlchemy e a
  repetição abre outra ligação ODBC real. É injecção controlada de falha, sem
  testar o túnel/rede de produção nem terminar sessões externas.
- Volume de 20 000 eventos/200 contas sintéticas, métricas do resumo HTTP,
  contagem de SELECT, pico Python e plano XML real da leitura de eventos.
  O executor mostra custos estimados e índices extraídos do plano, sem o XML
  integral. Custos estimados não são CPU/leituras lógicas medidas no servidor.

As fixtures começam numa base vazia, criam apenas o schema legado de contas
sintéticas e aplicam os scripts manuais; não usam `create_all()` como migração.
DDL e dados ficam numa transacção exterior. As sessões ORM juntam-se com
`rollback_only`, para que os commits dos serviços não confirmem essa transacção.
A limpeza reverte schema e dados; cada teste seguinte exige novamente base vazia.
Isto ensaia statements e fluxos HTTP sobre ODBC real, sem certificar durabilidade
após reinício, concorrência entre workers ou um serviço publicado em rede.

`DATETIME` arredonda para aproximadamente 3,33 ms. Os testes comparam a data
persistida entre remoções e logs, admitindo essa precisão na representação JSON
original. Não existe endpoint local de refresh tokens; a renovação de sessão
Clerk real pertence ao teste operacional, com a conta SQL activa como condição.

## Migração de utilização revista

[2026-11-05-usage-tables.sql](../tools/sql/2026-11-05-usage-tables.sql) conserva
nomes, tipos, defaults e índices existentes. Acrescenta `USE [Utils]`, guarda
de destino, transacção/rollback e validação de metadados. Mantém índices/colunas
adicionais da equipa que não contrariem o contrato. Não reescreve eventos nem
renomeia, remove ou repara automaticamente estruturas existentes.

Na reaplicação, um schema incompatível provoca erro e rollback, para revisão
manual. A substituição do nome de base só é feita pelo harness com o prefixo
descartável; o script entregue para aplicação manual continua a apontar para
`Utils`. A revisão foi executada e reaplicada em SQL Server 2014 na Etapa 4,
incluindo os cenários de recusa transaccional de schema incompatível.

## Preparação inicial em 24/11/2026

Em 24/11/2026, as duas variáveis de teste estão ausentes nos âmbitos processo,
utilizador e máquina. O driver ODBC 18 está instalado; não existe um alvo de
teste autorizado/configurado para iniciar a ligação. O executor termina com
código **2**, sem tentar credenciais ou bases da aplicação.

Os testes de recusa e contratos SQL podem passar sem servidor; isso não prova
DDL, driver, reaplicação, relatórios ou planos reais. Os 25 casos SQL estão
preparados e explicitamente ignorados enquanto faltar a configuração. Nenhuma
migração, conta ou configuração real foi alterada; a candidata não foi integrada
em `izi`. Os números da suite e os ficheiros constam do [registo da etapa](update-plan-2026-11.md).

## Execução real em 01/12/2026

A inspecção só de leitura confirmou a base
`OpenLDR_API_test_deactivation_validation`, SQL Server major **12**,
compatibilidade **120** e **zero tabelas de utilizador** antes do ensaio.
O executor terminou com **código 0**: **35 testes aprovados**, dos quais
**25 casos SQL reais** e 10 verificações estáticas, sem casos SQL ignorados.
A suite completa, já com os commits recentes de `izi` incorporados e a versão
2.1.3, terminou com **3 308 aprovados, 1 ignorado e nenhuma falha** em 47,04 s.
O único ignorado é o caso EID preexistente `single-row route`; os 25 casos SQL
passaram também nesta execução. Uma nova inspecção de leitura confirmou
**zero tabelas de utilizador** após a suite: schema e dados sintéticos revertidos.
O Swagger JSON/UI respondeu com HTTP 200 e versão 2.1.3, conservando
`localhost:5000` e os esquemas HTTP/HTTPS configurados pelo utilizador.

Na primeira execução, 24 dos 25 casos SQL passaram. O caso de remoção legada
enviava um token Clerk a uma rota que usa `@jwt_required()` de Flask-JWT e
recebeu 422 antes de chegar à autorização. O teste foi corrigido para obter os
tokens de Admin e da conta de controlo pelo login local. Verificou então o
403 sem privilégios, remoção autorizada, repetição, preservação da linha e do
histórico, bloqueio de JWT anteriores e novo login da conta activa. O contrato
de autenticação da API não foi alterado para satisfazer o teste.

Uma execução do cenário de volume produziu estas métricas:

| Medida | Resultado |
| --- | --- |
| Eventos / utilizadores sintéticos | 20 000 / 200 |
| SELECT no pedido HTTP de resumo | 3, incluindo a validação da conta |
| Duração no cliente | 0,5394 s |
| Pico de memória Python medido por tracemalloc | 0,914 MiB |
| Custo estimado do plano capturado | 1,49474 |
| Índice observado no plano | `PK_openldr_usage_events` |

São observações deste ensaio, sem limiar de desempenho certificado. O plano
capturado escolheu a chave primária; não prova o uso dos índices secundários
para todas as distribuições de dados. Custos estimados não substituem medidas
de CPU/leituras do servidor. A execução usa transacções revertidas e chaves
Clerk locais, sem validar durabilidade entre workers, Clerk em produção ou o
túnel de rede publicado. A suite completa e a inspecção final de limpeza são
registadas no [fecho da etapa](update-plan-2026-11.md).

## Ordem de publicação e fecho

1. Executar o executor no alvo descartável, resolver as falhas e registar
   versão/compatibilidade, contagens e métricas reais; concluir a suite. Os
   25 casos SQL desta etapa foram aprovados em 01/12/2026.
2. Registar a suite completa e confirmar a limpeza da base; integrar a versão
   2.1.3 localmente em `izi` apenas com os controlos aprovados.
3. Em homologação, aplicar/verificar primeiro as migrações de
   [contas](../sql/auth/001_add_user_is_active.sql) e utilização; executar a
   [verificação de contas](../sql/auth/002_verify_user_is_active.sql).
4. Publicar a API de teste e validar login, desactivação/repetição, JWT antigos,
   conta activa de controlo, relatório, pacientes e auditoria no modo seleccionado.
5. Após validação pessoal, o utilizador integra em `dev` e autoriza a Etapa 5.
   Na publicação final, as migrações verificadas precedem a API; reiniciar todos
   os workers. Conservar schema/histórico numa reversão e uma versão que respeite
   `is_active`. Não executar os testes de base vazia contra `Utils`.
