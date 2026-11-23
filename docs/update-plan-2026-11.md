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
| 1 | `fix/auth-permission-consistency` | Autorização coerente entre a pipeline e os serviços | Implementada e validada localmente; aguarda validação pessoal |
| 2 | `fix/legacy-permissions-rollout` | Transição segura das contas e da gestão via Clerk | Aguarda validação pessoal da etapa 1 |
| 3 | `fix/usage-report-validation` | Validação e limites dos relatórios de utilização | Planeada |
| 4 | `test/sqlserver-auth-usage` | Migrações e integração verificadas em SQL Server 2014 | Planeada; requer ambiente SQL de teste |
| 5 | `docs/api-contract-release` | Contrato público consolidado e roteiro de publicação | Planeada |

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
