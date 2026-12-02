# Plano de actualização da OpenLDR API

Plano de 23 de Novembro de 2026, a partir de `izi` no commit `b4547ab`.
O objectivo é estabilizar as permissões, a gestão de contas e os novos endpoints
de utilização e auditoria antes de iniciar doenças avançadas. A execução será
sequencial, com uma melhoria de cada vez e validação do utilizador entre etapas.

## Base da execução

A avaliação desta revisão encontrou **2 830 testes aprovados e 15 ignorados**.
Catorze dependem de SQL Server de teste e um é um caso anteriormente ignorado.
A API anuncia `2.0.0`. Existem oito novas rotas em [usage/routes.py](../usage/routes.py),
contas de serviço, permissões Clerk opcionais e recuperação de ligações SQL.

Com `PERMISSIONS_ENFORCED=1`, foram reproduzidos dois problemas de autorização:
uma conta `global` com `patientData=true` recebe 403 nas pesquisas de pacientes;
uma conta legada `user` recebe 403 nos relatórios mesmo depois da migração de
dashboards no Clerk.
Foi também reproduzido um 500 ao pedir o período `9999-12-31,9999-12-31` nos
relatórios de utilização. Estes resultados são da avaliação inicial; cada
etapa terá o seu próprio registo de testes e de aceitação.

## Branches e integração

1. Criar a branch da etapa numa worktree isolada, a partir do `izi` validado
   mais recente. Registar o commit de base e preservar alterações da equipa.
2. Implementar apenas o âmbito da etapa, com testes de regressão e documentação.
   Preparar commits pequenos, sem incluir ficheiros de outras melhorias.
3. Executar os testes dirigidos, a suite completa e `git diff --check`. Rever
   permissões, compatibilidade, migrações e dados sensíveis no diff.
4. Integrar localmente em `izi` apenas quando os critérios da etapa estiverem
   satisfeitos. Se `izi` entretanto avançar, rever a integração e voltar a
   validar as áreas afectadas antes do merge. Conservar a branch da melhoria.
5. Entregar commit/merge, ficheiros alterados, resultados, limitações e roteiro
   de validação da API ao utilizador.
6. O utilizador valida a API e faz pessoalmente o merge para `dev`. A etapa
   seguinte começa depois dessa validação; não acumular branches de correcções
   em execução. Push e publicação do serviço são operações separadas.

A branch `docs/update-plan-2026-11` guarda este plano. Não antecipa a integração
de nenhuma das cinco etapas abaixo.

| Ordem | Branch | Entrega principal | Estado |
| --- | --- | --- | --- |
| 1 | `fix/auth-permission-consistency` | Autorização coerente entre a pipeline e os serviços | Validada pessoalmente pelo utilizador em 24/11/2026 |
| 2 | `fix/legacy-permissions-rollout` | Transição segura das contas e da gestão via Clerk | Validada pessoalmente pelo utilizador em 24/11/2026 |
| 3 | `fix/usage-report-validation` | Validação e limites dos relatórios de utilização | Passagem à Etapa 4 autorizada pelo utilizador em 24/11/2026 |
| 4 | `test/sqlserver-auth-usage` | Migrações e integração verificadas em SQL Server 2014 | 25 casos SQL aprovados; izi/dev confirmados em d92abcc e limpeza autorizada em 01/12/2026 |
| 5 | `docs/api-contract-release` | Contrato público consolidado e roteiro de publicação | Implementada e tecnicamente validada em 01/12/2026; versão 2.1.4; aguarda validação pessoal |

## Etapa 1 Autorizar pedidos de forma coerente

A matriz abaixo é o contrato adoptado para executar a Etapa 1, após autorização
para iniciar o plano. Acompanha as permissões do dashboard administrativo.
Mantém a existência e o estado activo da conta SQL como condição em ambos os
modos, incluindo antes de qualquer leitura do cache.

| Regra | `PERMISSIONS_ENFORCED` desligado | `PERMISSIONS_ENFORCED=1` |
| --- | --- | --- |
| Relatórios VL, DPI e TB | Papel persistido por subdivisão | Dashboard autorizado no claim Clerk verificado |
| Dados identificáveis de pacientes | `Admin` persistido | Dashboard autorizado e `patientData=true` |
| Relatórios administrativos e auditoria | Claim Clerk `admin=true`, como no módulo actual | Claim Clerk `admin=true` |
| Contas de serviço | Comportamento existente explicitamente testado | Apenas operações previstas para a conta de serviço, sem pacientes nem administração |

Com a opção activa, Clerk é a fonte das permissões dos três dashboards, sem um
segundo bloqueio pelo papel SQL legado. A implementação não promove contas
para `Admin` ou `global` nem reescreve as atribuições locais. A Etapa 2 prepara
os claims e a transição operacional segundo esta matriz.

O trabalho concentra-se na [pipeline central](../utilities/controller_helpers.py),
nas [permissões](../utilities/permissions.py) e nos auxiliares usados pelos
serviços. Inventariar também dicionários, sugestões, eventos e auditoria:
cada rota deve ter uma regra explícita, sem acesso implícito por falta de
classificação. Preservar a independência de `admin` e `patientData`.

Critérios de aceitação:

- Exercitar contas realmente persistidas como `global`, `vl`, `dpi`, `tb_gx`,
  `tb_cl`, `user` e `Admin`, em ambos os modos; não usar apenas fixtures Admin.
- No modo proposto, uma conta activa não Admin com dashboard e `patientData`
  passa a autorização de pacientes; sem essa permissão recebe 403 antes da consulta.
- Contas ausentes/inactivas e JWT inválidos recebem 401. JWT anteriores à
  desactivação são recusados no pedido seguinte, incluindo com cache preenchido.
- Claims ausentes/malformados não concedem acesso; o modo desligado conserva
  a política anterior. Cobrir agregados VL e drill-downs TB que devolvem pacientes.
- Testar métodos de escrita, dicionários e sugestões para contas de serviço,
  documentando as operações permitidas em vez de assumir que todos os GET são seguros.

Executar os testes de permissões, pacientes, papéis, tokens, contas de serviço,
desactivação e cache, seguidos da suite completa.

## Etapa 2 Preparar a transição das contas

Adaptar [migrate_permissions.py](../tools/migrate_permissions.py) ao contrato
fechado na Etapa 1. A simulação deve identificar contas ausentes/inactivas,
papéis legados, permissões parciais e contas que ficariam bloqueadas. Preservar
atribuições já administradas e metadados não relacionados na reaplicação.

Documentar e testar o percurso completo: novas contas Clerk recebem `global`,
contas existentes mantêm o tratamento decidido, serviços usam nomes autorizados
e a gestão de utilizadores passa para Clerk quando a opção activa devolve 410
em `/auth/users`, `/auth/create`, `/auth/update` e `/auth/delete`.

Critérios de aceitação:

- Simulação sem escritas e reaplicação sem repor privilégios removidos.
- Verificação de que os JWT Clerk contêm o claim `openldr` esperado antes
  da activação; tratar explicitamente contas novas e existentes.
- Login local limitado às contas de serviço no modo activo; outra conta activa
  continua a autenticar-se pelo fluxo previsto para o seu tipo de conta.
- Nenhuma conta obtém `Admin` por metadados de perfil ou campos enviados no pedido.
- Os webhooks actualizam o perfil sem repor password, papel ou estado
  administrados; `user.deleted` continua a desactivar a conta sem apagar o histórico.
- A retirada dos endpoints não deixa a equipa sem um procedimento de gestão,
  desactivação e auditoria. Testar também a compatibilidade com a opção desligada.

Entregar uma simulação e um roteiro operacional. A aplicação da migração às
contas Clerk reais será uma operação específica, após revisão desse resultado;
os testes desta etapa usam dados sintéticos e chamadas externas substituídas.

## Etapa 3 Validar e limitar os relatórios de utilização

Corrigir a validação de datas em [usage/reports.py](../usage/reports.py),
incluindo overflow do fim exclusivo e do período anterior. Rejeitar pedidos
fora do intervalo suportado com 400, validar `dashboard` e `limit`, e definir
um limite documentado para a duração dos períodos. A proposta inicial é um
máximo configurável de 366 dias, a confirmar com o dashboard administrativo.

Evitar carregar indiscriminadamente todos os eventos em memória. Usar agregação
SQL ou processamento incremental, conforme o relatório, preservando totais
exactos e as sessões por utilizador/dashboard com intervalo de 30 minutos.
Não truncar eventos silenciosamente para satisfazer um limite técnico.

Critérios de aceitação:

- Datas extremas, intervalos invertidos, filtros inválidos e períodos acima
  do limite devolvem 400 sem expor SQL ou detalhes internos.
- Períodos normais, limites inclusivos, período anterior e resultados vazios
  mantêm os valores correctos dos seis relatórios administrativos.
- Uma amostra sintética de maior volume confirma os mesmos totais e permite
  registar o custo da consulta e o uso de memória da solução escolhida.
- Falhas ao registar visitas/acessos mantêm o comportamento operacional
  documentado; falhas de auditoria administrativa são sinalizadas.

Executar os testes de eventos, relatórios, sessões e registos de acesso, além
das regressões de privacidade dos logs e da suite completa.

## Etapa 4 Validar as migrações em SQL Server 2014

Usar uma base vazia e descartável, com credenciais de teste e dados sintéticos.
Seguir as protecções do [harness existente](../tests/test_user_deactivation_migration.py)
e do [guia de desactivação](user-deactivation.md). A configuração deste ambiente
é uma dependência da etapa e pode ser preparada enquanto se valida a etapa anterior.

Validar a migração de `is_active` e as [tabelas de utilização/auditoria](../tools/sql/2026-11-05-usage-tables.sql).
Rever a protecção da base de destino, transacções, reaplicação, tipos Unicode,
defaults e índices. Não usar `create_all()` como substituto da migração manual.

Critérios de aceitação:

- Os 14 testes SQL Server pendentes são executados e aprovados; acrescentar
  testes reais para as novas tabelas, INSERTs, leituras e reaplicação.
- A reaplicação conserva contas inactivas, `updated_at`, histórico e eventos.
- Verificar escrita/leitura com caracteres portugueses e a compatibilidade
  efectiva com SQL Server 2014, além da compilação SQLAlchemy.
- Exercitar os seis relatórios com agregação/leituras por lotes da Etapa 3,
  incluindo datas, sessões de 30/31 minutos, fronteiras de lotes, distinções de
  caixa/espaços finais e os agrupamentos BIN2/DATALENGTH/VARBINARY. Registar
  planos/índices e consumo no SQL de teste; o benchmark SQLite não os certifica.
- Validar na API de teste login activo, desactivação, repetição, JWT API/Clerk
  anteriores e a conta activa de controlo, conforme o modo de autorização.
- Testar recuperação de ligação interrompida em consultas de leitura: uma
  única repetição e erro genérico se a segunda tentativa também falhar.

Sem uma ligação de teste válida, registar esta etapa como pendente. Testes
ignorados ou SQLite não satisfazem os seus critérios de integração/publicação.

## Etapa 5 Consolidar o contrato e preparar a publicação

Consolidar o [README](../README.md), [Swagger](../utilities/swagger.py),
[histórico de versões](../CHANGELOG.md), [matriz de acesso](access-control.md)
e guias de migração. Incluir as oito novas rotas, claims, contas de serviço,
respostas 401/403/410, política de privacidade e configuração por ambiente.
O host do Swagger deve corresponder ao ambiente em que a API está publicada.

Cada etapa que alterar a API actualiza desde logo a versão central, o resumo
Swagger, README e changelog; esta consolidação final não adia essas actualizações.
Aplicar SemVer conforme o impacto: PATCH para correcções compatíveis, MINOR
para funcionalidades compatíveis e MAJOR para alterações incompatíveis.
Fechar o contrato publicado antes de atribuir o próximo número: a retirada
obrigatória de operações existentes exige tratamento de incompatibilidade.
Uma alteração apenas ao plano não modifica a versão da API.

Critérios de aceitação:

- `/apispec_1.json` e `/apidocs/` respondem com 200 e mostram a mesma versão
  registada no código e nos documentos, com exemplos dos dois modos.
- Suite completa aprovada, validação SQL real registada e diff revisto.
- O roteiro de validação manual cobre um acesso autorizado, outro proibido,
  pacientes com/sem permissão, contas de serviço, auditoria e JWT revogados.
- A publicação segue a ordem: validar em teste; aplicar e verificar migrações;
  preparar contas e claims; publicar a API e reiniciar todos os workers;
  validar os fluxos; activar a nova política apenas com os seus pré-requisitos
  satisfeitos. A gestão antiga só pode ser retirada com o fluxo substituto pronto.
- A reversão conserva schema e histórico e usa uma versão que respeite
  `is_active`. Desligar a opção de permissões não é uma reversão automática:
  pode mudar os acessos e tem de seguir a matriz aprovada.

## Entrada na fase de doenças avançadas

Após estas etapas e a validação do utilizador, definir os dados e indicadores de
CD4, CrAg e TB-LAM. O [módulo actual](../hiv/ad/) contém a estrutura inicial,
sem rotas registadas. A primeira entrega dessa fase deve começar por um conjunto
pequeno de indicadores, com fontes, fórmulas e resultados esperados acordados.

Incluir `ad` na política de permissões antes de publicar as suas rotas:
[KNOWN_DASHBOARDS](../utilities/permissions.py) reconhece actualmente apenas
`vl`, `eid` e `tb`. Definir também como `ad` se relaciona com `global`, com os
papéis legados e com o acesso a pacientes. Os testes têm de comprovar a recusa
de contas sem autorização para esta subdivisão.

## Registo de execução da Etapa 1

Branch `fix/auth-permission-consistency`, a partir de `izi` em `b4547ab`, numa
worktree isolada. O plano aprovado foi incorporado antes da implementação.
A entrega anuncia a versão **2.1.0**, conservando a opção de permissões desligada
por omissão. As alterações executáveis limitam-se à autorização central e à
classificação de pacientes partilhada com a auditoria; as restantes alterações
são testes, Swagger e documentação do contrato efectivo.

| Verificação | Resultado |
| --- | --- |
| Primeira execução dos novos casos, antes da correcção | 57 falhas e 119 aprovados |
| Novos casos de regressão após completar a cobertura | 184 aprovados, incluídos no conjunto dirigido |
| Conjunto dirigido de permissões, pacientes, serviço, utilização e auditoria | 418 aprovados |
| Suite completa | 3 014 aprovados, 15 ignorados, nenhuma falha |
| Inventário de rotas protegidas registadas | 161 pares rota/método cobertos pela política explícita |
| Swagger | JSON e UI com HTTP 200; versão 2.1.0; quatro operações retiradas documentam 410 |

Os 15 casos ignorados incluem os 14 SQL Server pendentes e um caso EID já
existente. Foram usados SQLite e JWT assinados com chaves sintéticas; não foram
contactados Clerk, SMTP ou bases clínicas. Não foram aplicadas migrações nem
alteradas contas ou configurações reais. A Etapa 4 continua necessária para
validar T-SQL e a publicação; não há nova migração SQL nesta entrega.

Validação pessoal da API em ambiente de teste:

1. Com a opção desligada, confirmar o acesso por papel local, incluindo uma
   subdivisão permitida, outra proibida e pacientes reservados ao Admin.
2. Com a opção activa e JWT Clerk renovados, validar uma conta SQL `user` ou
   `global` com `dashboards=["vl"]`: relatório VL 200, relatório EID/TB 403,
   paciente VL 403 sem `patientData`. Com essa capacidade, a pesquisa sem nome
   deve chegar à validação 400; usar apenas dados sintéticos nas pesquisas reais.
3. Confirmar dicionários com/sem dashboard, sugestões da família correcta e
   distinção entre `admin=true` e `patientData=true`.
4. Confirmar uma conta de serviço autorizada: relatórios/dicionários 200,
   pacientes/sugestões/eventos/administração 403; login pessoal HS256 recusado
   no modo activo e gestão de contas com 410.
5. Desactivar uma conta sintética pelo fluxo de teste previsto, confirmar o
   bloqueio do JWT anterior no pedido seguinte e outra conta activa operacional.
   Conferir a auditoria de um acesso autorizado a pacientes sem guardar filtros.
6. Confirmar a versão 2.1.0 no Swagger. Após a validação, o utilizador faz
   pessoalmente o merge para `dev` e autoriza a Etapa 2.

Ficheiros da entrega, incluindo o plano aprovado:

- [Autorização central](../utilities/controller_helpers.py),
  [política de permissões](../utilities/permissions.py) e
  [reutilização da classificação pela auditoria](../usage/service.py).
- [Novos testes HTTP](../tests/test_permission_consistency.py) e
  [expectativa de dicionários sem claim](../tests/test_permissions.py).
- [Versão](../utilities/api_version.py), [template Swagger](../utilities/swagger.py)
  e [docstrings das operações de autenticação](../auth/auth_controller.py).
- [README](../README.md), [changelog](../CHANGELOG.md),
  [matriz de acesso](access-control.md), [sugestões](suggestions.md),
  [desactivação](user-deactivation.md) e [orientações do projecto](../CLAUDE.md).
- Este [plano de actualização](update-plan-2026-11.md) e o
  [índice das melhorias](priority-improvements.md).

## Registo de execução da Etapa 2

Em 24 de Novembro de 2026, o utilizador confirmou a validação da Etapa 1 e
autorizou esta etapa. Branch `fix/legacy-permissions-rollout`, em worktree isolada,
a partir de `izi` no commit `12be181`. Versão **2.1.1**, reflectida automaticamente
no Swagger pela constante central. A configuração local de host/esquemas do
Swagger existente em `izi` foi preservada, sem entrar no commit da melhoria.

A migração passa a ler o estado SQL, preserva quaisquer chaves de permissões já
administradas e distingue restrições válidas de valores parciais/malformados.
Não altera papéis SQL nem reactiva contas. Administração exige email principal
verificado e único; reparações explícitas também podem ser simuladas. Antes de
cada escrita, relê a conta Clerk, compara permissões e envia só as chaves geridas.
As ferramentas inicializam apenas o bind `users`. Nomes de serviço respeitam os
50 caracteres de `user_id`, reservando quatro para o prefixo `svc-`.

O [roteiro operacional entregue](permissions-rollout.md) contém a simulação,
comandos, códigos de saída, configuração/verificação dos claims, renovação dos
JWT, gestão substituta dos 410, autoria da auditoria e procedimento de
desactivação com o serviço existente. Não foram criadas novas rotas de gestão.

| Verificação | Resultado |
| --- | --- |
| Novos casos de regressão | 68 aprovados, incluídos no conjunto dirigido |
| Migração, claims, webhooks, serviços, permissões, desactivação e Swagger | 452 aprovados |
| Suite completa após a revisão final | 3 082 aprovados, 15 ignorados, nenhuma falha |
| Simulação sintética de sete contas | Três propostas e três bloqueios de revisão; zero PATCH e zero escritas SQL; saída 3 |
| Ciclo Clerk por HTTP, nos dois modos | Criação global, perfil conservado, desactivação auditada, repetição estável, JWT anterior 401 e controlo activo 200 |
| Swagger JSON/UI | HTTP 200, versão e descrição 2.1.1, quatro operações documentam 410 |
| Ajuda das ferramentas | Opções de simulação, ambiente, reparação e preflight disponíveis sem chamadas externas |

Os 15 testes ignorados continuam a ser 14 SQL Server e um EID pré-existente.
Testes com SQLite, JWT/Svix assinados sinteticamente e respostas Clerk substituídas;
não foram contactados Clerk, SMTP ou bases clínicas reais. A simulação entregue é
sintética. Não foram executadas migrações, inventários reais ou PATCH em contas
da equipa. A Etapa 4 e a validação pessoal da API permanecem necessárias.

Limites operacionais: o estado SQL é uma fotografia por execução e o par
GET/PATCH Clerk não é atómico. Evitar edições concorrentes de permissões e repetir
o inventário após alterações. Código 0 não certifica prontidão global; JWT, SQL,
acessos HTTP, webhooks e gestão administrativa têm validações próprias. A migração
não escreve automaticamente a auditoria administrativa em nome de um utilizador.

Validação pessoal antes de autorizar a Etapa 3:

1. Confirmar Swagger 2.1.1 e executar a simulação no ambiente de teste, revendo
   contas legadas, inactivas, ausentes, parciais e os destinatários de administração.
2. Aplicar apenas as atribuições aprovadas em teste; renovar JWT e usar o
   verificador com `--permissions` e a capacidade esperada. Confirmar via HTTP um
   acesso autorizado, outro proibido, pacientes com/sem capacidade e administração.
3. Retirar uma permissão no backend Clerk, renovar o JWT e repetir a simulação;
   não deve haver reposição automática. Testar a reparação administrativa primeiro
   sem `--apply`, se necessária.
4. Validar criação/actualização via webhook, entrega e repetição de `user.deleted`,
   preservação do histórico e recusa do JWT anterior, com outra conta activa de controlo.
5. Confirmar login de serviço e o fluxo operacional de gestão/auditoria antes
   de activar a opção que devolve 410 nos endpoints antigos. Conferir o modo desligado.
6. Após validar, o utilizador integra pessoalmente em `dev` e autoriza a Etapa 3,
   relativa aos limites e à validação dos relatórios de utilização.

Ficheiros desta entrega:

- [Migração Clerk](../tools/migrate_permissions.py),
  [validações e aplicação restrita a users](../tools/permission_readiness.py),
  [verificador de JWT](../tools/check_clerk_token.py) e
  [criação de serviços](../tools/create_service_account.py).
- [Regressões de transição](../tests/test_permissions_rollout.py),
  [testes da migração](../tests/test_migrate_permissions.py) e
  [testes do verificador](../tests/test_check_clerk_token.py).
- [Versão central](../utilities/api_version.py), [README](../README.md),
  [changelog](../CHANGELOG.md) e [orientações do projecto](../CLAUDE.md).
- [Matriz de acesso](access-control.md), [roteiro operacional](permissions-rollout.md)
  e este [plano de actualização](update-plan-2026-11.md).

## Registo de execução da Etapa 3

O utilizador confirmou a Etapa 2 e autorizou a Etapa 3 em 24/11/2026.
Branch `fix/usage-report-validation`, em worktree isolada a partir de `izi`
no commit `0f5ef7c`. A versão passa a **2.1.2**, incluindo o Swagger pela
constante central e as descrições dos seis relatórios. O template de host/esquemas
local do utilizador foi preservado fora do commit desta melhoria.

Os relatórios validam datas ISO estritas, datas representáveis em `DATETIME`,
fim exclusivo e período anterior antes das consultas a eventos. O limite
adoptado é a proposta de 366 dias inclusivos, configurável em
`USAGE_REPORT_MAX_DAYS` ou `[Usage] report_max_days`. Valores inválidos ou
repetidos de dashboard/limite e filtros não suportados devolvem 400.

Contagens mensais, páginas e acessos usam agregação SQL. As sessões projectam
três colunas por lotes de 1 000 eventos, com estado por utilizador/dashboard,
preservando a fronteira de mais de 30 minutos. Nenhum evento é truncado.
Os logs de falhas de utilização/auditoria e do auxiliar de acesso a pacientes
passam a guardar só a classe da excepção e contexto fixo autorizado, sem SQL,
parâmetros ou tracebacks. Visitas/acessos continuam a tolerar falhas de escrita;
a auditoria administrativa continua a sinalizá-las com 500 e rollback.

| Verificação | Resultado |
| --- | --- |
| Primeira execução de regressões antes da correcção | 95 falhas e 48 aprovados |
| Casos novos após completar a cobertura | 174 aprovados, incluídos no conjunto dirigido |
| Utilização, sessões, auditoria, pacientes, privacidade, permissões, serviços e Swagger | 718 aprovados |
| Suite completa | 3 256 aprovados, 15 ignorados, nenhuma falha |
| Equivalência dos seis relatórios | 6 003 eventos não ordenados e amostra de acessos; filtros, dois meses, empates e fronteiras preservados |
| Compilação SQLAlchemy para SQL Server | DATEPART, GROUP BY, TOP, BIN2, DATALENGTH e VARBINARY verificados; não constitui execução real |
| Benchmark do resumo, 100 000 eventos/200 contas sintéticas | Totais iguais: 200 utilizadores, 6 000 sessões, 30 por utilizador e anterior vazio |
| Custo local da referência / implementação por lotes | Dois SELECT em ambas; 10,0871 s / 1,7049 s; pico Python 152,293 MiB / 1,080 MiB |
| Swagger JSON/UI | HTTP 200, versão 2.1.2, seis contratos de período e limites 1–100 nos dois rankings |

Os 15 casos ignorados mantêm os 14 SQL Server pendentes e um caso EID anterior.
Foram usados SQLite, dados sintéticos e JWT assinados localmente, sem bases
clínicas, Clerk ou SMTP reais. Não se alteraram contas ou configurações reais,
nem se aplicaram migrações. A medição exclui a preparação, buffers nativos e
CPU SQL; a execução/planos de SQL Server 2014 permanecem na Etapa 4.

O [guia dos relatórios](usage-reports.md) documenta parâmetros, erros, complexidade,
benchmark reproduzível e validação manual. A memória das sessões depende dos
pares de utilizador/dashboard, e as respostas sem ranking dependem dos grupos;
o limite de dias não garante um limite de volume. A activação/publicação exige
a validação SQL real e as migrações existentes antes da versão da API.

Validação pessoal antes de autorizar a Etapa 4:

1. Confirmar Swagger 2.1.2 e um mês de dados conhecidos nos seis relatórios.
   Rever campos, totais, período anterior, filtros e desempates dos rankings.
2. Pedir um ano bissexto, exactamente o máximo configurado e um dia acima;
   confirmar 200/200/400. Confirmar `9999-12-31,9999-12-31`, datas invertidas,
   dashboard desconhecido/repetido e limite fora de 1–100 com HTTP 400.
3. Confirmar que os relatórios agrupados não ignoram `dashboard` e que só os
   rankings aceitam `limit`. Conferir 401/403 antes de validar filtros de pedidos
   sem autenticação/administração.
4. Em teste, validar a tolerância a falhas de visitas/acessos, o erro explícito
   da auditoria e os logs sem conteúdo SQL ou parâmetros privados.
5. O utilizador valida a API e integra pessoalmente em `dev`. A etapa seguinte
   aguarda essa confirmação e uma base SQL Server 2014 descartável com as
   protecções do harness de migrações; esta etapa não inicia essa operação.

Ficheiros desta entrega:

- [Relatórios](../usage/reports.py), [controladores e Swagger](../usage/controller.py),
  [escritas de utilização/auditoria](../usage/service.py) e
  [guarda de logging de pacientes](../utilities/controller_helpers.py).
- [Regressões](../tests/test_usage_report_validation.py) e
  [benchmark reproduzível](../tools/benchmark_usage_reports.py).
- [Versão](../utilities/api_version.py), [README](../README.md),
  [changelog](../CHANGELOG.md) e [orientações do projecto](../CLAUDE.md).
- [Configuração por ambiente](../.env.example) e
  [configuração INI](../configs/configs.ini.example).
- [Guia de relatórios](usage-reports.md) e este [plano](update-plan-2026-11.md).

## Preparação da Etapa 4 — execução SQL pendente

Em 24/11/2026, o utilizador autorizou a Etapa 4. Foi criada a worktree/branch
`test/sqlserver-auth-usage` a partir de `izi` em `eb5cc6b`. A candidata anuncia
**2.1.3-rc.1** no Swagger, README e changelog. A branch `izi` permanece na
versão 2.1.2; não há merge desta preparação enquanto faltar validação SQL real.

A verificação encontrou o driver ODBC 18 instalado, mas nenhuma das duas
variáveis de teste configurada no processo, utilizador ou máquina. Não se
usaram ligações do INI da API nem bases clínicas. Foi pedida a configuração
de uma base SQL Server 2014 vazia e descartável; a execução dependente aguarda
esse acesso. O [roteiro SQL](sqlserver-validation.md) documenta a preparação.

Trabalho concluído na branch isolada:

- Guarda comum de alvo explícito, recusa de configuração parcial, base diferente
  e qualquer tabela de utilizador preexistente. Não procura credenciais da API.
- Migração de utilização com destino `Utils`, transacção/rollback e validação
  de colunas, PK/identidade, defaults UTC e índices. Conserva nomes/contrato e
  não repara automaticamente alterações incompatíveis. Não executada em T-SQL.
- Onze casos SQL novos, além dos 14 anteriores: fluxos HTTP de contas/JWT nos
  dois modos, histórico e reaplicação, relatórios Unicode/agrupamentos/lotes,
  defaults/identidades, rejeições e métricas/plano XML com 20 000 eventos.
- Repetição de leitura com falha controlada na ligação de prova própria e
  nova ligação ODBC no segundo ensaio, sem terminar sessões externas. Este
  cenário não representa uma falha real do túnel de produção.
- Executor que exige SQL Server 2014, major 12 e compatibilidade 120; uma versão
  posterior não substitui essa certificação. Casos ignorados ou desmarcados
  impedem sucesso. Opções pytest herdadas não podem ocultar os casos da etapa.

| Verificação efectivamente disponível | Resultado |
| --- | --- |
| Guardas e contratos estáticos de migração | 37 aprovados; não executam T-SQL |
| Conjunto dirigido de integração/guardas, regressões de contas/utilização, repetição e Swagger | 268 aprovados, 25 casos SQL ignorados |
| Suite completa | 3 283 aprovados, 26 ignorados, nenhuma falha |
| Executor da Etapa 4 | Código 2 por falta de configuração; não tentou uma ligação alternativa |
| Swagger JSON/UI da candidata | HTTP 200 e versão 2.1.3-rc.1 |
| Migrações, driver, reaplicação, relatórios e planos em SQL Server 2014 | **Não executados; continuam pendentes** |

Os 26 ignorados são os 25 casos SQL e o caso EID pré-existente. Os testes
de controlo usam doubles para verificar recusas e códigos de saída; não são
evidência de uma base SQL acessível. Não foram aplicadas migrações, alteradas
contas/configurações reais ou recolhidas métricas SQL. A configuração local
Swagger em `izi` foi preservada.

Para concluir: fornecer as duas variáveis do alvo descartável, executar
`python -m tools.validate_sqlserver_stage` nesta worktree, resolver as falhas,
registar os resultados efectivos e repetir a suite. Só então promover a versão
final, rever a integração e fazer o merge para `izi`. A validação pessoal e o
merge para `dev` continuam a cargo do utilizador; a Etapa 5 ainda não começou.

Ficheiros preparados:

- [Migração de utilização](../tools/sql/2026-11-05-usage-tables.sql),
  [guarda de alvo](../tools/sqlserver_test_target.py) e
  [executor](../tools/validate_sqlserver_stage.py).
- [Harness de migração de contas](../tests/test_user_deactivation_migration.py),
  [integração SQL nova](../tests/test_sqlserver_auth_usage.py) e
  [testes das recusas](../tests/test_sqlserver_test_safety.py).
- [Versão candidata](../utilities/api_version.py), [.env de exemplo](../.env.example),
  [README](../README.md), [changelog](../CHANGELOG.md) e
  [orientações do projecto](../CLAUDE.md).
- [Roteiro SQL](sqlserver-validation.md), [guia de desactivação](user-deactivation.md)
  e este [plano](update-plan-2026-11.md).

## Fecho técnico da Etapa 4 — 01/12/2026

O utilizador disponibilizou a base descartável
`OpenLDR_API_test_deactivation_validation` e as duas variáveis de teste num
`.env` local ignorado pelo Git, na worktree isolada. Foram carregadas apenas
essas chaves no processo, sem usar credenciais/bases da API e sem instalar
dependências. A inspecção de leitura confirmou SQL Server **major 12**,
compatibilidade **120** e base vazia antes do ensaio.

A ligação original recusou a cadeia do certificado. Apenas no processo de
teste foi usado `Encrypt=yes;TrustServerCertificate=yes`; o ficheiro local,
a configuração da aplicação e a confiança do sistema foram preservados.
O [roteiro SQL](sqlserver-validation.md) regista a limitação e a preparação
necessária para repetir o ensaio com validação de certificado.

Na primeira execução, 24 casos SQL passaram e um teste de remoção legada
recebeu 422 porque enviava um JWT Clerk à rota Flask-JWT. A correcção
`e0ee228` obtém tokens pelo login local, confirma 403 para a conta sem privilégios
e volta a autenticar a conta activa após desactivar a conta alvo. Preserva o
contrato da API, sem alterar a autenticação para acomodar o teste.

Antes da suite completa, os commits `cf7a8b5` e `f013a4c` de `izi` foram
incorporados na branch isolada pelo merge `21975e4`. Foram preservados o host
Swagger local e o modo debug da execução directa, sem alterações adicionais
nesse código da equipa. A versão central, o resumo Swagger, o README e o
changelog passam de candidata para **2.1.3**.

| Verificação executada | Resultado |
| --- | --- |
| Executor de certificação SQL Server 2014 | Código 0; 35 aprovados, incluindo os 25 casos SQL reais |
| Suite completa após incorporar `izi` | 3 308 aprovados, 1 ignorado, nenhuma falha; 47,04 s |
| Casos SQL dentro da suite completa | 25 executados e aprovados, nenhum ignorado |
| Único teste ignorado | Caso EID anterior, `single-row route` |
| Inspecção após a suite | Base de teste com zero tabelas de utilizador |
| Swagger JSON e UI | HTTP 200, versão 2.1.3; host/esquemas locais preservados |
| `git diff --check` | Sem erros |
| Ligações locais na documentação revista | 173 verificadas, nenhuma em falta |

O ensaio de 20 000 eventos/200 utilizadores mediu, no executor dirigido,
0,5394 s, 0,914 MiB de pico Python e três SELECT no pedido HTTP (incluindo
validação da conta). O plano capturado usou `PK_openldr_usage_events`, com
custo estimado 1,49474. A suite completa voltou a executar o cenário
(0,5127 s, 0,912 MiB). São observações sintéticas, sem certificação de SLA,
CPU/leituras do servidor, durabilidade entre workers ou rede/Clerk publicados.

Inventário final da etapa (15 ficheiros, relativamente ao `izi` em `f013a4c`):

- [Exemplo de ambiente](../.env.example), [README](../README.md),
  [changelog](../CHANGELOG.md) e [orientações do projecto](../CLAUDE.md).
- [Versão central](../utilities/api_version.py) e
  [resumo Swagger](../utilities/swagger.py).
- [Migração manual de utilização/auditoria](../tools/sql/2026-11-05-usage-tables.sql),
  [guarda de destino](../tools/sqlserver_test_target.py) e
  [executor da etapa](../tools/validate_sqlserver_stage.py).
- [Testes de migração de contas](../tests/test_user_deactivation_migration.py),
  [integração SQL de contas/utilização](../tests/test_sqlserver_auth_usage.py) e
  [testes das recusas](../tests/test_sqlserver_test_safety.py).
- [Roteiro SQL](sqlserver-validation.md),
  [guia de desactivação](user-deactivation.md) e este plano.

A entrega integra localmente esta branch em `izi` após os controlos técnicos;
não publica a API nem altera bases da aplicação. Para validar em homologação,
aplicar primeiro a [migração de contas](../sql/auth/001_add_user_is_active.sql)
e a migração de utilização/auditoria, executar a
[verificação de contas](../sql/auth/002_verify_user_is_active.sql), publicar
a API de teste e validar login, acesso autorizado/negado, desactivação/repetição,
JWT anteriores, conta activa de controlo e histórico. O utilizador faz depois
o merge para `dev` e autoriza a Etapa 5. A ordem de publicação mantém as
migrações verificadas antes da API e reinício dos workers.

## Fecho técnico da Etapa 5 — 01/12/2026

O utilizador autorizou a etapa após confirmar a integração das anteriores.
`izi` e `dev` já apontavam para `d92abcc`; o merge confirmou não haver alterações
por integrar. As 12 worktrees históricas, limpas e com commits integrados, foram
removidas. As branches e o histórico ficaram preservados; a configuração local
de teste foi conservada no `.env` ignorado da worktree principal.

A branch isolada `docs/api-contract-release` parte de `d92abcc` e anuncia
**2.1.4**, PATCH compatível. Não publica AD/EPTS, não concede capacidades novas,
não altera indicadores, contratos de resposta ou defaults locais e não acrescenta
migrações. O modo debug de execução directa e as opções SQL da equipa foram
preservados. A integração desta entrega termina em `izi`; publicação e a
integração posterior em `dev` seguem a validação/instrução do utilizador.

### Entrega

- [Contrato público](api-contract.md): modos de autenticação, claims, serviços,
  oito rotas de utilização/auditoria, estados HTTP, privacidade e configuração.
- [Roteiro de integração/publicação](release-checklist.md): verificações,
  migrações antes da API, contas/claims, WSGI, reinício, matriz manual e reversão.
- [Integração AD/EPTS](module-integration.md),
  [modelo de indicador](templates/indicator-contract.md) e
  [entrada do módulo AD](../hiv/ad/README.md): fontes/regras e acesso antes de
  publicar CrAg, TB-LAM e CD4; depois inventário e migração de reports EPTS.
- [Registo único](../utilities/route_registry.py), usado pela aplicação, pela
  fixture principal e pelo [verificador de contrato](../tools/check_api_contract.py).
  O verificador não abre SQL/HTTP externo e recusa documentação em falta,
  referências quebradas, classificação de acesso inexistente e regressões de
  autenticação/estados relevantes. Não substitui testes HTTP de autorização.
- [Swagger](../utilities/swagger.py) configurável por ambiente, com cópias
  independentes e validação de host/esquemas sem repetir valores inválidos.
  Omissões preservam localhost/HTTP. Login e webhook deixam de herdar Bearer
  na documentação; Svix fica explícito, assim como 422 legado e 500 de utilização.

### Validação executada

| Verificação | Resultado |
| --- | --- |
| Novos casos de contrato/configuração, sem SQL/HTTP externo | 37 aprovados |
| Conjunto dirigido: contrato, Swagger, permissões, configuração SQL e cultura TB | 307 aprovados |
| Suite completa com alvo SQL explícito | 3 345 aprovados, 1 ignorado; 53,60 s; código 0 |
| Casos SQL na suite completa | 25 realmente executados e aprovados; nenhum ignorado |
| Único caso ignorado | EID anterior, `single-row route` |
| Inspecção de limpeza após a suite | SQL Server major 12, compatibilidade 120, zero tabelas de utilizador |
| Contrato público | Código 0; 167 operações e 167 caminhos documentados; Swagger JSON/UI 200 |
| Paridade contra `d92abcc` | Caminhos, nomes de endpoints e métodos preservados |
| Compilação Python dos auxiliares/entrada/testes novos | Sem erros |
| Ligações locais na documentação revista | 268 verificadas, nenhuma em falta |
| Diff e credenciais de teste | `git diff --check` sem erros; password ausente das alterações |

O alvo foi a base descartável `OpenLDR_API_test_deactivation_validation`.
Foram carregadas apenas as duas variáveis de teste. Como na Etapa 4, a cadeia
do certificado só foi aceite no processo de teste, mantendo a encriptação;
o ficheiro local e a configuração da API ficaram intactos. Os dados sintéticos
e o DDL foram revertidos. A amostra de 20 000 eventos registou 0,5611 s,
0,912 MiB de pico Python e três SELECT; não é uma certificação de SLA/rede/Clerk.

### Ficheiros da etapa — 25 ficheiros

- [Versão](../utilities/api_version.py), [Swagger](../utilities/swagger.py),
  [registo de rotas](../utilities/route_registry.py) e [entrada Flask](../app.py).
- [Docstrings de contas/webhook](../auth/auth_controller.py) e
  [utilização/auditoria](../usage/controller.py), sem mudança da lógica de negócio.
- [Verificador](../tools/check_api_contract.py),
  [novos testes](../tests/test_api_contract_release.py),
  [fixture](../tests/conftest.py) e [teste Swagger](../tests/test_swagger_docstrings.py).
- [Exemplo de ambiente](../.env.example),
  [exemplo INI](../configs/configs.ini.example), [README](../README.md),
  [changelog](../CHANGELOG.md) e [orientações](../CLAUDE.md).
- [Contrato](api-contract.md), [publicação](release-checklist.md),
  [integração](module-integration.md), [modelo](templates/indicator-contract.md),
  [AD](../hiv/ad/README.md), [acesso](access-control.md),
  [transição Clerk](permissions-rollout.md), [utilização](usage-reports.md),
  [SQL](sqlserver-validation.md) e este plano.

### Passagem para AD e EPTS

Depois da validação pessoal da API 2.1.4, a próxima entrega é AD-01: identificar
as tabelas/colunas/fontes de CrAg, TB-LAM e CD4 e fechar o primeiro indicador e
a política AD nos dois modos. Só depois implementar um conjunto de cada vez.
Para EPTS faltam URL/IDs e consultas/filtros dos reports Metabase e a escolha
dos primeiros 1–3 reports. O motor e a origem não foram presumidos, nem foram
criados binds, credenciais, permissões ou endpoints EPTS nesta etapa.

## Complemento 2.1.5 — Swagger automático e plano AD — 01/12/2026

Por pedido do utilizador, a branch isolada `fix/swagger-branch-environment`
parte de `izi` em `755b428`. Substitui a edição manual de hosts/esquemas por
selecção no arranque, sem alterar as 167 operações, autenticação ou bases SQL.

| Branch | Host | Ordem dos esquemas |
| --- | --- | --- |
| `izi` | `localhost:5000` | `http,https` |
| `dev` | `dev.openldr.org.mz` | `https,http` |
| `master`, aliases `main`/`prod`/`production` | `api.openldr.org.mz` | `https,http` |

O repositório possui `master` como branch principal existente; a associação
a produção foi explicitada durante esta entrega. A leitura usa o HEAD deste
checkout e suporta ficheiros `gitdir` de worktrees, sem executar Git. Branches
de trabalho, HEAD destacado ou metadados indisponíveis usam o perfil local.
`OPENLDR_ENV` escolhe explicitamente o perfil em instalações sem Git;
`SWAGGER_HOST`/`SWAGGER_SCHEMES` mantêm precedência por campo. Valores vazios
conservam o perfil. Reiniciar depois de mudar de checkout; os destinos precisam
de receber esta versão antes de beneficiar da selecção automática.

O [plano de implementação AD](ad-implementation-plan.md) organiza a recepção
dos indicadores, contratos de fonte/contagem/filtros, política AD e entregas
sequenciais de CrAg, TB-LAM e CD4, por modelos, serviços, controladores e rotas.
Não presume fórmulas, campos ou resultados ainda não fornecidos. A primeira
fase aguarda os indicadores; EPTS continua numa fase posterior separada.

| Verificação executada | Resultado |
| --- | --- |
| Novos testes de perfis/precedência/metadata Git | 26 aprovados |
| Conjunto dirigido, incluindo contrato/Swagger existente | 64 aprovados |
| Suite completa com SQL de teste explícito | 3 371 aprovados, 1 ignorado; 53,48 s; código 0 |
| Casos SQL nativos | 25 executados e aprovados, nenhum ignorado |
| Único caso ignorado | EID anterior, `single-row route` |
| Contrato público | Código 0; 167 operações/caminhos, Swagger JSON/UI 200 |
| Limpeza SQL após a suite | SQL Server major 12, compatibilidade 120, zero tabelas de utilizador |

A ligação SQL usou o alvo descartável previamente fornecido, carregando apenas
as duas variáveis de teste. O certificado foi aceite só no processo de ensaio,
com encriptação preservada; nenhum ficheiro local, conta ou configuração real
foi alterado. Não há migração nova e os dados sintéticos foram revertidos.

Ficheiros desta entrega:

- [Selecção Swagger](../utilities/swagger.py), [versão](../utilities/api_version.py),
  [novos testes](../tests/test_swagger_branch_environment.py) e
  [regressões do contrato](../tests/test_api_contract_release.py).
- [Exemplo de ambiente](../.env.example), [exemplo INI](../configs/configs.ini.example),
  [README](../README.md), [changelog](../CHANGELOG.md) e [orientações](../CLAUDE.md).
- [Contrato público](api-contract.md), [publicação](release-checklist.md),
  [integração](module-integration.md), [entrada AD](../hiv/ad/README.md),
  [plano AD](ad-implementation-plan.md) e este registo.

Entrega local em `izi` depois dos controlos, preservando as branches `dev` e
`master` para integração posterior conforme a validação/instrução do utilizador.

## AD-01 — SQL candidato e proposta de endpoints — 01/12/2026

Branch `feat/ad-sql-indicator-contracts`, base `izi` em `e226349`.
Recebidas duas imagens, um URL Power BI repetido e DDL dos três ensaios.
Consulta das páginas confirmou os cartões e o rótulo CD4 `<200`; glossário
sem definições publicadas. O utilizador clarificou que o objectivo é backend/API.

Entregues [inventário e dependências](ad-dashboard-indicators.md),
[proposta HTTP](ad-endpoint-plan.md),
[inventário SQL e métricas candidatas](../sql/ad/README.md) e testes nativos.
O inventário contém a lista completa de 13 ficheiros desta entrega e a evidência.
O plano sequencial começa agora por CD4, depois TB-LAM e CrAg/cascatas.

Validação: 16 novos casos AD, 3 387 aprovados/1 skip EID na suite completa,
41/41 SQL nativos em SQL Server 2014/compatibilidade 120. Base descartável vazia
depois dos testes. Contrato 2.1.5 com 167 operações/caminhos sem alterações.
Sem migração ou execução automática de SQL; sem rotas/permissões/modelos novos.

Integração técnica local em `izi` após estes controlos. A aprovação das regras,
mapas, população e referência continua pendente antes de publicar indicadores.
Próximo trabalho: fechar contrato CD4, acesso AD-02 e dois endpoints CD4 com
modelos/serviços/controladores/Swagger. Fontes clínicas EPTS ainda necessárias.
`dev`/produção mantêm-se para integração pelo utilizador após validação.

## AD-02 — política de acesso — 01/12/2026

Branch `feat/ad-access-policy`, base `izi` em `0076fd0`, API **2.1.6**.
`ad` é reconhecido no Clerk e no namespace, eventos/filtros de utilização,
classificação de auditoria e ferramentas de inventário/verificação. Concessão
humana explícita; a migração inicial e os serviços continuam VL/EID/TB.
Serviços não consultam AD nos dois modos, mesmo com papel SQL Admin/global.
O alias de sugestões HIV aceita a capacidade AD, sem conceder outros ensaios.

Preservados os papéis legados, verificação de conta activa por pedido,
independência de pacientes/administração, perfis Swagger por branch e 167
operações. Não houve alteração de contas ou metadados Clerk reais, DDL ou
publicação de rotas clínicas. Probes AD só existem em aplicações de teste.

Validação: **3 494 aprovados, um skip EID anterior**, 55,12 segundos; **43/43
SQL nativos** aprovados, incluindo dois casos AD-02 de JWT, serviços,
inactivação, controlo activo, eventos e auditoria em SQL Server 2014.
O verificador de contrato confirmou 2.1.6/167 operações sem problemas.
Testes anteriores que tratavam AD como desconhecido passaram a usar EPTS ou
um domínio não atribuído; continuam a comprovar recusa de capacidades desconhecidas.

Ficheiros alterados:

- [Política](../utilities/permissions.py), [gate](../utilities/controller_helpers.py),
  [migração de permissões](../tools/migrate_permissions.py),
  [Swagger](../utilities/swagger.py), [versão](../utilities/api_version.py) e
  [documentação dos eventos](../usage/controller.py).
- [Testes AD](../tests/test_ad_access_policy.py),
  [SQL AD](../tests/test_sqlserver_ad_access.py),
  [eventos](../tests/test_usage_events.py), [relatórios](../tests/test_usage_reports.py),
  [validação de filtros](../tests/test_usage_report_validation.py),
  [contrato](../tests/test_api_contract_release.py),
  [verificador JWT](../tests/test_check_clerk_token.py) e
  [rollout](../tests/test_permissions_rollout.py).
- [README](../README.md), [orientações](../CLAUDE.md), [changelog](../CHANGELOG.md),
  [acesso](access-control.md), [rollout](permissions-rollout.md),
  [contrato público](api-contract.md), [utilização](usage-reports.md),
  [publicação](release-checklist.md), [módulos](module-integration.md),
  [plano AD](ad-implementation-plan.md), [endpoints](ad-endpoint-plan.md),
  [entrada AD](../hiv/ad/README.md) e este registo.

Durante a execução, o utilizador aprovou as regras iniciais CD4 e autorizou a
primeira implementação, com evolução futura. Após merge técnico em `izi`,
seguir para AD-03 numa branch própria: dois endpoints CD4, campos/datas/chaves
explicitados, testes e versão MINOR. `dev` continua para integração manual.

## AD-03 — dois endpoints CD4 iniciais — 01/12/2026

Branch `feat/ad-cd4-first-indicators`, base `izi` em `f9cd1cd`.
Após aprovação inicial do utilizador, implementados GET
`/hiv/ad/cd4/summary/indicators/` e
`/hiv/ad/cd4/summary/indicators_by_month/`. API **2.2.0**, **169 operações**.
O [contrato CD4 v1](cd4-api.md) documenta fonte, métricas, pedidos, respostas,
filtros, publicação e limites da primeira entrega.

Usa `dbo.CD4`, bind `ad`, `RegisteredDateTime`, `EncryptedPatientID`, `CD4Count`.
**Registo histórico:** este contrato inicial foi substituído pela correcção
CD4 3.0.0 documentada na secção seguinte; não usar CD4Count como resultado final.
Última linha por pessoa, numérico ≥0 sem rejeição, baixo <200; séries mensais
independentes dos distincts do período. Conta registos laboratoriais, sem
presumir população de pedidos EPTS. Projecção Core sem PK inventada; sem
`create_all`, DDL da fonte, pacientes individuais ou batches SQL expostos por HTTP.
Preservada a política AD-02; cache AD não foi activado nesta entrega.

Validação: **64 novos testes**, incluindo **11 SQL nativos**; suite completa
**3 558 aprovados, um skip EID anterior** em 79,07 segundos; gate **54/54 SQL**.
Motor SQL Server 2014, major 12/compatibilidade 120, alvo explicitamente
descartável e revertido. Contrato Swagger 2.2.0/169 caminhos sem problemas.
Casos incluem contagens, filtros/idades, NULL/vazio, fronteiras, repetidos,
rejeição, calendário, total distinto mensal/período, IDs ambíguos, JWT
anterior à inactivação e erros genéricos sem dados sensíveis.

Ficheiros alterados nesta entrega:

- [Projecção CD4](../hiv/ad/cd4/models/cd4.py),
  [serviços](../hiv/ad/cd4/services/cd4_summary.py),
  [controladores](../hiv/ad/cd4/controllers/cd4_summary.py),
  [rotas CD4](../hiv/ad/cd4/routes.py), [agregador AD](../hiv/ad/routes.py),
  [schemas Swagger](../hiv/ad/cd4/swagger.py),
  [registo comum](../utilities/route_registry.py),
  [Swagger comum](../utilities/swagger.py) e [versão](../utilities/api_version.py).
- [Testes HTTP/contrato](../tests/test_cd4_api.py) e
  [integração SQL](../tests/test_sqlserver_cd4_api.py).
- [Contrato CD4](cd4-api.md), [README](../README.md),
  [orientações](../CLAUDE.md), [changelog](../CHANGELOG.md),
  [acesso](access-control.md), [rollout](permissions-rollout.md),
  [contrato público](api-contract.md), [publicação](release-checklist.md),
  [inventário](ad-dashboard-indicators.md), [proposta HTTP](ad-endpoint-plan.md),
  [plano AD](ad-implementation-plan.md), [módulos](module-integration.md),
  [entrada AD](../hiv/ad/README.md) e este registo.

Merge técnico local em `izi` depois dos controlos. Aceitação contra dados reais
e desempenho de produção permanecem separados da certificação com fixtures.
O utilizador valida esta primeira versão antes de iniciar TB-LAM ou integrar
manualmente em `dev`. Não há migração nova; configurar/verificar bind AD antes
de publicar a API. Worktrees concluídas são removidas só depois de integradas
e limpas, conservando branches/histórico e configurações locais.

## AD-03 — correcção após revisão do CD4 — 01/12/2026

Branch isolada `fix/cd4-contract-drilldown-dates`, criada a partir de `izi`
870e8d4. API **3.0.0**: a alteração das respostas e dos filtros CD4 é uma quebra
explícita do contrato inicial. Os outros módulos mantêm os seus contratos.

- Resultado final confirmado pelo utilizador: **CD4FinalResult**, sem fallback.
- Registos por RegisteredDateTime; testes por AnalysisDateTime ou explicitamente
  AuthorisedDateTime. Disponibilidade usa testados, CD4 baixo usa disponíveis.
- Listas por província por defeito, `requesting_facility`, filtros pelo nome de
  distrito/US e desagregação para o nível seguinte; parser/Swagger comuns.
- Mapeamento completo das 108 colunas, sem PK presumida ou criação da fonte.
- Pacientes por unidade com paginação, autorização e auditoria comuns.
  Clerk: AD + patientData; legado: Admin. Serviços recusados, JWT de conta
  inactiva recusado mesmo com cache activado.
- README, Swagger, contrato, planos e publicação actualizados; SQL AD-01
  mantém-se candidato manual, com diferenças para o HTTP documentadas.

Validação final: **3 571 aprovados, um skip EID anterior**, 81,58 segundos.
**58/58 casos SQL nativos** aprovados no alvo explicitamente descartável,
SQL Server major 12/compatibilidade 120. O novo teste de ano bissexto teve uma
fixture de datas corrigida antes desta execução final. Contrato/Swagger após
actualização dos destaques: **100 testes dirigidos aprovados**. Verificador:
**3.0.0, 170 operações/170 caminhos, sem problemas**. Inspecção posterior
confirmou zero tabelas de utilizador no alvo SQL; dados/DDL revertidos.
Credenciais não foram incluídas nas alterações. Não se contactou a base
clínica real nem se alterou o ficheiro de ambiente ou permissões reais.

Integração local em `izi` depois destes controlos; `dev` permanece para merge
pessoal do utilizador após aceitação. Sem push/deploy, migração nova ou AD-04
antecipada. Reiniciar a API e seguir o [contrato CD4](cd4-api.md) para a
validação funcional antes de TB-LAM. Paridade com Power BI e desempenho com
volume real continuam dependentes de validação específica.

## CD4 — relatórios no padrão dos módulos em produção — 02/12/2026

Branch isolada `feat/cd4-production-reporting`, baseada em `izi` 07a062e.
Entrega **API 4.0.0**, com **209 operações/209 caminhos**, incluindo 42 GET CD4.
A revisão do utilizador pediu requests menores, datas internas e áreas iguais
a VL/TB/DPI. Foi reproduzida a rejeição indevida de província vazia antes da
correcção. Campos vazios agora significam ausência de filtro.

- Sumário por província, unidades com drill-down automático por localização,
  laboratórios por TestingFacilityCode/Name e filtros geográficos Testing.
- Todas as províncias/locais existentes na fonte, incluindo zero no intervalo;
  não se fabrica uma lista administrativa a partir de dados inexistentes.
- Registos/rejeições por RegisteredDateTime, testes por AnalysisDateTime,
  validações/TAT por AuthorisedDateTime. Sem selector temporal público.
- Removidos date_basis/test_date_basis, facility_type, disaggregation e age_group
  dos requests CD4. Intervalo/localização e código de laboratório bastam;
  pacientes mantêm paginação e filtro relevante de resultado.
- Registos laboratoriais e séries mensais, sexo, idade, amostra, faixas CD4,
  motivos de rejeição, TAT e dados por província para mapa. COUNT de linhas,
  separado dos dois sumários anteriores de utentes distintos.
- CD4FinalResult sem fallback; corte operacional aprovado <200 células/mm³,
  sem confundir com cópias/ml/positividade. Modelo completo e política de
  autenticação/conta activa/pacientes/auditoria preservados. Sem nova migração.

Validação: **161 testes CD4 dirigidos aprovados, 56 SQL nativos**. A primeira
execução dirigida detectou ordenação textual dos meses (10 antes de 8); foi
corrigida para ordenação numérica antes desta evidência final. Suite completa:
**3 655 aprovados, um skip EID anterior**, em **107,06 s**; gate **99/99 SQL
nativos aprovados**. Swagger/contrato: **4.0.0, 209 operações, zero problemas**.
Motor de teste SQL Server major 12/compatibilidade 120, explicitamente vazio e
descartável. Inspecção posterior confirmou zero tabelas de utilizador. DDL e
dados sintéticos revertidos; não houve acesso à base clínica real nem alteração
do ambiente ou concessões reais. O certificado autoassinado só foi aceite na
string do processo de teste, com encriptação mantida, como no procedimento anterior.

Merge local em izi apenas após estes controlos, dev para integração pessoal
do utilizador. Sem push/deploy ou avanço para TB-LAM/CrAg antes da aceitação.
O [guia CD4](cd4-api.md) regista o inventário, exemplos, unidades, limites e
ficheiros alterados. Testes não certificam paridade Power BI ou desempenho em
volume real. Avaliar plano/índices da enumeração agregada de locais antes de publicar.

## VL — testes por tipo de amostra e equipamento — 02/12/2026

Branch isolada `feat/vl-specimen-equipment-reports`, baseada em `izi` 31401b0.
Entrega aditiva **API 4.1.0**, **215 operações/215 caminhos**. Seis GET novos,
duas dimensões nas áreas existentes summary/facilities/laboratories. Relatórios
anteriores e o contrato CD4 4.0.0 preservados.

Foi inspeccionado o schema e valores agregados no bind VL configurado, por
AnalysisDateTime entre 2025-12-02 e 2026-12-03 exclusivo. Sem dados identificáveis,
DDL/DML ou alterações de configuração. Confirmados SAT/Plasma e SAT/Sangue Total,
os aliases de equipamentos solicitados e valores não mapeados. Não há dicionário
de analisadores/amostras visível na base inspeccionada; não se inventaram
famílias a partir de prefixos. As expressões finais foram também executadas
na fonte em leitura e conservaram a mesma população analisada nas duas dimensões.

- Mapeamento único de amostras: plasma, DBS, sangue total; SAT pela descrição.
  Contradições, outros códigos e vazios permanecem grupos contáveis explícitos.
- Seis famílias de equipamento e respectivos aliases, com outros/não informado.
- Uma query SQL agrupada por serviço; AnalysisDateTime, dias inteiros inclusivos,
  filtros comuns, nacional/Requesting/Testing conforme a área. Sem exclusão PoC.
- GROUP BY com literais só de constantes do código, filtros de cliente como binds.
  Fonte contada por linhas; não se presume pessoa/amostra física única.
- Autorizações e Admin legado por US mantidos; JWT de conta desactivada recusado.
- Swagger/README/changelog/guia e checklist actualizados. Sem migração.

Validação dirigida: **115 testes aprovados**, incluindo **14 SQL nativos**.
Suite completa: **3 714 aprovados, um skip EID anterior**, em **115,33 s**.
Gate: **113/113 casos SQL nativos aprovados**. Contrato: **4.1.0, 215 operações,
zero problemas**. O teste CD4 que fixava a versão global em 4.0.0 passou a
usar a fonte API_VERSION, preservando a verificação em versões aditivas futuras.
Testes sintéticos só no alvo vazio/descartável, SQL Server major 12/compatibilidade
120, com rollback. Inspecção posterior do alvo e controlo de credenciais fazem
parte do fecho. A evidência de fonte é pontual, não certifica todos os códigos
históricos ou desempenho em volume real.

Integração local em izi após verificações; dev reservado à integração pessoal
do utilizador depois da aceitação. Sem push/deploy. Reiniciar a API e seguir o
[guia VL](vl-test-dimensions.md) para validar os seis relatórios, incluindo os
casos SAT, vazios, outros, aliases e limites do último dia.

### CD4 — motivos de rejeição por famílias (API 5.0.0)

Branch isolada `feat/cd4-rejection-groups`, base izi `5a4da75`. Agrupamento
partilhado em laboratories/facilities, sem novos requests ou rotas. Mantém
RegisteredDateTime, geografia, permissões e contagens de linhas. Os campos
antigos passam a valores representativos; novos `rejection_group` e
`source_reasons` permitem adaptar o consumidor e reconciliar os pares originais.
É uma alteração MAJOR limitada a esses dois relatórios. Pacientes conservam
os motivos originais. Swagger, README, contrato e checklist actualizados.

Consulta só de leitura da fonte CD4 encontrou 51 pares, dois vazios/NULL.
Expressão final executada em leitura: 49 pares informados, 18 famílias,
conservação de contagens. Grupos solicitados e equivalências adicionais
explícitas, sem correspondência fuzzy. Valores opacos ficam em other com
detalhe; ausência de motivo não se converte numa rejeição.

Validação dirigida: **100 aprovados**, incluindo **55 casos SQL nativos**.
Os testes cobrem aliases, descrição sem código, acentos/espaços, conflitos,
desconhecidos, reconciliação, NULL/vazios, intervalos de registo independentes,
fim inclusivo, locais zero, filtros/drill-down, conta desactivada e permissões.
Escritas apenas no alvo descartável explícito, major 12/compatibilidade 120,
com rollback. Sem migração nova, push ou deploy; integração em izi após revisão,
dev pelo utilizador após aceitação. Guia: [motivos CD4](cd4-rejection-groups.md).

Fecho técnico: suite **3 724 aprovados, um skip EID anterior**, em **86,63 s**;
gate **122/122 SQL nativos aprovados**. Contrato **5.0.0, 215 operações/215
caminhos**, zero problemas. Alvo SQL de teste confirmado vazio após rollback.
