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

| Ordem | Branch proposta | Entrega principal |
| --- | --- | --- |
| 1 | `fix/auth-permission-consistency` | Autorização coerente entre a pipeline e os serviços |
| 2 | `fix/legacy-permissions-rollout` | Transição segura das contas e da gestão via Clerk |
| 3 | `fix/usage-report-validation` | Validação e limites dos relatórios de utilização |
| 4 | `test/sqlserver-auth-usage` | Migrações e integração verificadas em SQL Server 2014 |
| 5 | `docs/api-contract-release` | Contrato público consolidado e roteiro de publicação |

## Etapa 1 Autorizar pedidos de forma coerente

Antes de alterar o código, fechar a matriz de acesso para cada modo. O contrato
proposto abaixo acompanha as novas permissões do dashboard administrativo.
Mantém a existência e o estado activo da conta SQL como condição em ambos os
modos, incluindo antes de qualquer leitura do cache.

| Regra | `PERMISSIONS_ENFORCED` desligado | `PERMISSIONS_ENFORCED=1` proposto |
| --- | --- | --- |
| Relatórios VL, DPI e TB | Papel persistido por subdivisão | Dashboard autorizado no claim Clerk verificado |
| Dados identificáveis de pacientes | `Admin` persistido | Dashboard autorizado e `patientData=true` |
| Relatórios administrativos e auditoria | Claim Clerk `admin=true`, como no módulo actual | Claim Clerk `admin=true` |
| Contas de serviço | Comportamento existente explicitamente testado | Apenas operações previstas para a conta de serviço, sem pacientes nem administração |

Com a opção activa, esta proposta usa Clerk como fonte das permissões dos três
dashboards, sem um segundo bloqueio pelo papel SQL legado. Se a regra escolhida
for exigir também o papel persistido, documentar essa intersecção e adaptar a
Etapa 2 para alinhar as atribuições locais antes da activação. A escolha deve
ficar resolvida antes da implementação, sem promover contas em massa para
`Admin` ou `global` como forma de contornar os bloqueios.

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
