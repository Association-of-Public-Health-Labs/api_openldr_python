# Histórico de versões da OpenLDR API

## 5.0.0 — CD4: famílias de motivos de rejeição — 02/12/2026

- `laboratories/rejection_reasons/` e `facilities/rejection_reasons/` CD4 passam
  a agrupar motivos equivalentes por local/família. Mantêm HTTP, filtros,
  RegisteredDateTime e permissões; 215 operações na API, sem novas rotas.
- `rejection_group` identifica a família. `rejection_code`/`rejection_reason`
  são agora representativos; `source_reasons` preserva pares originais e
  contagens. **MAJOR:** adaptar os consumidores destes dois relatórios.
- Grupos fornecidos e equivalências adicionais verificadas na fonte, com
  regras explícitas. Códigos desconhecidos ficam em other com detalhe;
  NULL/NULL e vazios não se tornam rejeições. Locais sem eventos mantêm zero.
- Inspecção real exclusivamente de leitura: 51 pares, 49 com informação;
  expressão final produziu 18 famílias, preservando contagens. Sem dados
  identificáveis ou alterações à fonte. Restantes contratos preservados.
- Swagger, README e [guia do agrupamento](docs/cd4-rejection-groups.md)
  actualizados, incluindo mapa, adaptação, validação e publicação.
- Validação: **3 724 aprovados, um skip EID anterior**, **122/122 SQL nativos
  aprovados**. Dirigidos: 100 aprovados/55 SQL. Contrato 5.0.0/215 operações,
  sem problemas; alvo SQL 2014 descartável vazio após rollback.

Sem migração nova. Verificar migrações anteriores antes da API; validar em
teste/izi, adaptar consumidores e reiniciar os workers. Integração em dev
continua reservada ao utilizador após aceitação.

## 4.1.0 — VL por tipo de amostra e equipamento — 02/12/2026

- Seis GET novos: `tested_samples_by_specimen_type/` e
  `tested_samples_by_equipment/` em `summary`, `facilities` e `laboratories`.
  API com **215 operações**. Não altera os relatórios existentes ou CD4.
- Contagem de linhas analisadas por AnalysisDateTime, ambos os dias incluídos,
  filtros comuns VL e agrupamento nacional, geográfico ou por laboratório.
  Sem exclusão implícita de equipamentos/laboratórios PoC.
- Amostras: PL/PSC/SAT-Plasma, DBS com as duas descrições fornecidas,
  SAT-Sangue Total/SA. SAT requer descrição; combinações inconsistentes,
  códigos não mapeados e campos vazios permanecem grupos explícitos.
- Equipamentos: grupos C6800, Alinity, Panther, m2000, m-PIMA/PIMA e GeneXpert
  com todos os aliases indicados. Outros códigos não são classificados por prefixo.
- Inspecção real, apenas de leitura, de schema/códigos/descrições na fonte VL;
  confirmados os dois usos de SAT. Expressões finais verificadas na fonte,
  conservando a população analisada nas duas dimensões. Sem dados de pacientes.
- Mapeamento e queries partilhados, GROUP BY com literais estáticos, filtros
  parametrizados, autenticação/conta activa/cache e Admin legado por US preservados.
  Swagger, README e [guia dos relatórios VL](docs/vl-test-dimensions.md) actualizados.
- Validação final: **3 714 aprovados, um skip EID anterior; 113/113 casos SQL
  nativos aprovados**. Testes dirigidos: **115 aprovados, 14 SQL nativos**.
  Contrato: **4.1.0, 215 operações**, sem problemas. Alvo descartável vazio
  após rollback; consultas adicionais à fonte real foram apenas SELECT.

MINOR aditivo, sem migração. Manter as migrações anteriores de contas/utilização
antes da API, validar em teste/izi e reiniciar os workers. `dev` continua para
integração pessoal do utilizador após aceitação.

## 4.0.0 — CD4 no padrão dos módulos em produção — 02/12/2026

- CD4 organizado em `summary`, `facilities`, `laboratories` e `patients`:
  **42 GET CD4**, **209 operações na API**. Restantes módulos preservados.
- Requests com intervalo de datas e localização; laboratórios também aceitam
  código. Província vazia significa todas as províncias da fonte. Totais e
  séries mantêm locais sem movimento; distrito/US seguem a localização
  seleccionada, sem controlar a desagregação por parâmetros adicionais.
- Datas internas fixas: registos/rejeições por RegisteredDateTime, análises
  por AnalysisDateTime, validações/TAT por AuthorisedDateTime. Pacientes têm
  rotas separadas para essas populações; autorização e auditoria mantidas.
- Novos relatórios de registos de amostras e séries mensais, sexo, idade,
  tipo de amostra, faixas CD4, motivos de rejeição, TAT e dados por província
  para mapa. Agrupamentos SQL simples; não carregam pacientes para agregar.
- Resultado exclusivamente CD4FinalResult; baixo <200 células/mm³. Não se
  confunde com cópias/ml, supressão ou positividade. Os relatórios de amostras
  contam linhas da fonte; os sumários de utentes distintos permanecem separados.
- Modelo completo de 108 colunas preservado; sem migração ou alteração da
  fonte clínica. Swagger, README, contratos e guias actualizados.
- Validação: **3 655 aprovados, um skip EID anterior; 99/99 casos SQL nativos
  aprovados**. Contrato Swagger 4.0.0/209 operações, sem problemas. Testes
  dirigidos CD4: **161 aprovados, incluindo 56 SQL nativos**. Alvo de teste
  inspeccionado vazio após rollback; detalhes no [guia CD4](docs/cd4-api.md).

**MAJOR:** retirar `date_basis`, `test_date_basis`, `facility_type`,
`disaggregation` e `age_group` dos requests CD4. A data pertence ao serviço e
o cliente escolhe o relatório do evento. Conservar as migrações anteriores
de contas/utilização antes da API; validar em teste e em izi antes de dev.
Ver [contrato, exemplos e limites CD4](docs/cd4-api.md).

## 3.0.0 — correcção do contrato CD4 — 01/12/2026

- Após revisão do utilizador, os dois agregados CD4 devolvem listas com
  `requesting_facility`, província por defeito e desagregação distrito/US,
  reutilizando parser e parâmetros Swagger comuns. A unidade é filtrada pelo
  nome, como VL/EID. Retirado o envelope inicial `data/totals/meta`.
- Resultado final confirmado: **CD4FinalResult**, sem fallback para CD4Count ou
  PoCCD4Count. Registos usam RegisteredDateTime; testes usam AnalysisDateTime
  ou explicitamente AuthorisedDateTime. As populações são independentes;
  disponibilidade usa testados como denominador, CD4 baixo usa disponíveis.
- Modelo Core completo com as 108 colunas do DDL, tipos/comprimentos correctos,
  sem inventar PK ou criar/alterar a fonte. Datas opcionais com janela comum de
  12 meses, limite 367 dias inclusivos para acomodar anos bissextos.
- Novo GET `/hiv/ad/cd4/patients/by_facility/`: última pessoa no recorte,
  resultado final, campos clínicos seleccionados, paginação SQL até 500,
  permissões e auditoria comuns. AD + patientData no modo Clerk; Admin legado.
  Serviços recusados e conta activa verificada antes de toda consulta/cache.
- Swagger, README, contrato CD4, planos e guias de publicação actualizados.
  Scripts AD-01 continuam candidatos manuais de cascata: a data única desses
  scripts não reproduz as novas populações independentes do contrato HTTP.
- Validação final: **3 571 aprovados, um skip EID anterior; 58/58 casos SQL
  nativos aprovados**. Contrato: **170 operações**, sem problemas. Base de
  teste inspeccionada vazia após rollback. Evidência e lista dos 24 ficheiros
  no [guia CD4](docs/cd4-api.md).

**MAJOR:** quebra explícita do contrato CD4 inicial de 2.2.0; adaptar os
consumidores CD4 antes de publicar. Contratos VL/EID/TB preservados. Sem
migração nova; as migrações anteriores de contas/utilização precedem a API.

## 2.2.0 — primeiros endpoints CD4 — 01/12/2026

- Dois GET: `/hiv/ad/cd4/summary/indicators/` e
  `/hiv/ad/cd4/summary/indicators_by_month/`, com
  [contrato CD4 v1](docs/cd4-api.md) aprovado inicialmente pelo utilizador.
- Fonte `dbo.CD4` no bind AD, `RegisteredDateTime`, `EncryptedPatientID` e
  `CD4Count`; última linha por pessoa, disponibilidade numérica sem rejeição,
  baixo `<200`. Contam registos laboratoriais; pedidos clínicos EPTS não são inferidos.
- Datas obrigatórias inclusivas, até 366 dias; geografia solicitante, idades,
  desagregações, percentagens/NULL e metadados de qualidade. Série mensal com
  calendário; totais do período distintos dos somatórios mensais.
- Projecção Core sem PK presumida, sem alterar/criar a fonte. IDs duplicados
  no recorte recusam cálculo ambíguo. SQL parametrizado/agregado no SQL Server
  2014; não há pacientes individuais ou batches manuais executados por HTTP.
- Controladores usam autorização/erros comuns, capacidade AD explícita e
  recusa de serviços preparada em 2.1.6. Swagger e registo partilhado actualizados.
- 64 testes novos (11 SQL nativos). Suite completa: **3 558 aprovados, um skip
  EID anterior; 54/54 casos SQL nativos aprovados**. Contrato: **169 operações**.

MINOR com rotas novas, sem migração. Preparar bind AD antes de publicar;
fontes clínicas, TB-LAM e CrAg ficam para entregas seguintes. Paridade dos
totais Power BI e desempenho em volume real dependem de aceitação separada.

## 2.1.6 — AD-02: preparação de acesso AD — 01/12/2026

- Capacidade Clerk `ad` explícita para o namespace AD, comum a CD4, TB-LAM e
  CrAg. O papel SQL não substitui o claim no modo activo; pacientes e
  administração continuam independentes. Modo legado conserva `ad`/`global`/`Admin`.
- Lista de serviços separada dos dashboards humanos: serviços mantêm VL/EID/TB
  e não acedem a AD nos dois modos, mesmo com papel SQL Admin/global.
- Migração inicial continua sem AD, preservando concessões/restrições existentes.
  Inventário e verificador de JWT reconhecem concessões AD explícitas, sem
  executar alterações no Clerk. O alias de sugestões HIV aceita humanos com AD.
- Eventos e relatórios administrativos de utilização aceitam `dashboard=ad`;
  classificação de auditoria identifica o namespace AD. Swagger/documentação
  actualizados. Sem novas rotas clínicas, migrações ou modelos AD.
- Testes com contas e JWT assinados, rotas apenas de teste, cache, pacientes,
  serviços e inactivação; dois casos novos de integração SQL Server 2014.

Preparação PATCH da política para os endpoints seguintes: **167 operações**
mantidas. Nenhuma conta/metadado real alterado. A publicação dos primeiros
endpoints CD4 fica para a etapa seguinte, após validar fontes/regras.

## Preparação AD-01 — sem alteração da API 2.1.5 — 01/12/2026

- Recebidos os indicadores laboratoriais/clínicos de duas páginas Power BI e
  o DDL de CD4, TBLam e Cryptococcus. Acrescentados
  [inventário e dependências](docs/ad-dashboard-indicators.md) e
  [proposta HTTP](docs/ad-endpoint-plan.md), começando pelos dois agregados CD4.
- Dois [scripts SQL manuais](sql/ad/README.md): inventário sem identificadores
  e métricas laboratoriais candidatas com parâmetros, mapas explícitos,
  deduplicação, cascatas, meses, geografia e qualidade. São SQL Server 2014;
  sem alterações persistentes, migração ou execução automática pela API.
- Dezasseis testes SQL nativos novos com dados sintéticos. Regras de pessoas,
  pedidos, elegibilidade, tratamentos e coortes ainda exigem validação; não
  se afirma paridade DAX nem se infere informação clínica de exames isolados.

Nenhuma rota/modelo/permissão nova publicada. A API continua com 167 operações
e versão 2.1.5; o próximo MINOR acompanha os primeiros endpoints AD completos.

## 2.1.5 — Swagger por branch e plano de implementação AD — 01/12/2026

- O Swagger selecciona host e ordem dos esquemas no arranque: `izi` usa
  localhost com HTTP primeiro; `dev` usa o host de homologação com HTTPS
  primeiro; `master` (também `main`, `prod`, `production`) usa o host de produção
  com HTTPS primeiro. Não é necessário editar/comentar valores ao trocar de branch.
- Leitura de HEAD normal e de worktrees sem executar Git. Branches de trabalho,
  checkout destacado ou metadados ausentes usam o perfil local. `OPENLDR_ENV`
  selecciona explicitamente izi/dev/prod, incluindo instalações sem Git.
- `SWAGGER_HOST` e `SWAGGER_SCHEMES` continuam a substituir campos individuais;
  valores vazios preservam o perfil. Opções inválidas não são repetidas nos erros.
- Acrescentado o [plano AD](docs/ad-implementation-plan.md), com recepção dos
  indicadores, fontes, política de acesso, modelos/serviços/controladores/rotas,
  testes e branches sequenciais. Fórmulas e endpoints aguardam os indicadores.

PATCH compatível, sem novas rotas, migrações SQL ou alterações de autenticação.
Reiniciar a API depois de alterar o checkout; a branch de destino deve receber
esta versão. O perfil Swagger não altera os binds ou a configuração de segurança.
Validação: 26 novos casos de selecção de ambiente; 3 371 testes aprovados e um
caso EID anterior ignorado na suite completa, incluindo 25 casos SQL reais.

## 2.1.4 — contrato público e preparação das próximas integrações — 01/12/2026

- Registo único de rotas partilhado pela aplicação, suite e ferramenta de
  verificação; conserva os 167 caminhos/métodos actuais, sem publicar AD/EPTS.
- Swagger configurável por `SWAGGER_HOST` e `SWAGGER_SCHEMES`, com validação
  sem expor valores inválidos. Omissões conservam localhost e os esquemas locais.
- Documentação de login/webhook sem Bearer herdado, com os três headers Svix;
  clarificados 422 da gestão legada e 500 dos oito endpoints de utilização/auditoria.
  Não se alteram os mecanismos de autenticação ou corpos das respostas.
- `python -m tools.check_api_contract` verifica cobertura de rotas, versão,
  referências, autenticação documentada, estados relevantes e classificação
  da política activa, sem abrir SQL nem contactar serviços externos.
- Consolidados o [contrato público](docs/api-contract.md),
  [roteiro de publicação](docs/release-checklist.md),
  [integração AD/EPTS](docs/module-integration.md) e
  [modelo de indicador](docs/templates/indicator-contract.md).

PATCH compatível: sem novas rotas, alterações de permissões, mudança das
omissões locais ou migração adicional. Novas operações AD/EPTS exigirão uma
entrega MINOR própria, fontes/regras aprovadas e controlo de acesso explícito.
A validação operacional do ambiente e publicação continuam separadas do merge.
Validação desta entrega: 3 345 testes aprovados, um caso EID anterior ignorado,
25 casos SQL Server 2014 efectivamente aprovados e 167 operações com cobertura
Swagger e paridade de caminhos, endpoints e métodos face à base `d92abcc`.

## 2.1.3 — validação SQL Server 2014 da Etapa 4 — 01/12/2026

- A migração de utilização/auditoria passa a declarar `Utils` como destino,
  confirmar a base, usar uma transacção e rejeitar colunas, chaves, defaults ou
  índices incompatíveis. Execução nativa, reaplicação, preservação de eventos
  e rollback verificados numa base SQL Server 2014 descartável.
- Harness reforçado para recusar qualquer tabela de utilizador preexistente,
  configuração parcial e ligações a outra base, sem procurar credenciais da API.
- Acrescentados 11 casos de integração a SQL Server 2014: autenticação e JWT nos
  dois modos, histórico/reaplicação, relatórios, Unicode/agrupamentos, defaults,
  alterações incompatíveis, repetição de leitura e plano/medição de volume.
  Os 25 casos SQL reais (14 de migração e 11 de integração) foram executados
  e aprovados em SQL Server major 12, compatibilidade 120.
- Suite completa aprovada: 3 308 testes e um caso EID anterior ignorado.
  A inspecção final confirmou zero tabelas na base descartável após rollback.
- O executor `python -m tools.validate_sqlserver_stage` exige engine 12 e
  compatibilidade 120. Falta de configuração dá código 2; casos SQL ignorados,
  desmarcados ou falhados impedem código 0. Não usa SQLite como substituto.
- Corrigido o ensaio de remoção legada para obter tokens pelo login local,
  preservando o contrato Flask-JWT existente. Verificados o 403 da conta sem
  privilégios e o login da conta activa de controlo após a desactivação.

A versão central e o Swagger anunciam 2.1.3. Não há novas rotas nem mudança
de permissões. O [roteiro SQL](docs/sqlserver-validation.md) documenta os
resultados nativos, limites do ensaio e ordem de publicação: migrações verificadas
antes da nova API. Contas e bases da aplicação não foram alteradas; os dados
sintéticos foram revertidos. A validação pessoal da API e o merge para `dev`
continuam a cargo do utilizador.

## 2.1.2 — validação e processamento dos relatórios de utilização

- Os seis GET de utilização validam datas ISO estritas, limites de `DATETIME`
  SQL Server, ordenação e duração inclusiva. O máximo é configurável, com 366
  dias por omissão. Datas extremas e período anterior inválido devolvem 400
  antes de consultar eventos, em vez de provocarem overflow ou erro SQL.
- Dashboards desconhecidos/vazios, parâmetros repetidos e filtros não suportados
  devolvem 400. `limit` aceita inteiros de 1 a 100 nos dois rankings; omitido ou
  vazio conserva os defaults 10/5. Os dois relatórios agrupados não aceitam
  `dashboard`, evitando ignorar silenciosamente esse filtro.
- Contagens mensais, páginas e acessos a pacientes são agregadas na base.
  Relatórios de sessões lêem só três colunas por lotes de 1 000 eventos e
  mantêm estado por utilizador/dashboard. A regra de mais de 30 minutos,
  o período anterior, desempates e totais são preservados, sem truncar eventos.
- Falhas de visitas/acessos continuam toleradas; falhas de auditoria administrativa
  devolvem 500. Os logs dessas falhas e dos relatórios guardam a classe do erro,
  sem mensagens de excepção, SQL, parâmetros nem tracebacks.
- Versão central/Swagger, parâmetros Swagger, exemplos de configuração, README
  e [guia dos relatórios](docs/usage-reports.md) actualizados. Inclui regressões
  e benchmark sintético reproduzível, sem ligações reais.

Esta correcção PATCH conserva rotas e respostas válidas dentro dos limites
documentados. Pedidos anteriormente tolerados com filtros ignorados ou períodos
excessivos passam a 400; dividir períodos maiores ou rever explicitamente a
configuração. Não altera a política de permissões nem acrescenta migrações SQL.
A execução das consultas em SQL Server 2014 e a avaliação de planos/índices
continuam na Etapa 4, antes de publicar em produção.

## 2.1.1 — transição segura das contas, em validação

- A simulação da migração Clerk cruza `user_id`, papel e `is_active` com SQL,
  identificando contas ausentes/inactivas, papéis legados e permissões parciais.
  Não modifica SQL nem reactiva contas. A aplicação exige `--apply` explícito.
- Qualquer chave de permissão existente impede a atribuição inicial automática.
  Reaplicar conserva restrições, valores `false` e dashboards vazios; metadados
  parciais ou inválidos exigem revisão. Metadados alheios às permissões são preservados.
- Administração exige email principal verificado e único no inventário Clerk.
  `--grant-admin` permite simular uma reparação explícita; contas ausentes,
  inactivas ou bloqueadas não recebem permissões. Antes de cada PATCH, a ferramenta
  relê a conta Clerk e recusa alterações de permissões entretanto observadas.
- A verificação de JWT ganha `--permissions` e verificações de dashboard,
  `patientData` e `admin`, sempre após validar a assinatura Clerk RS256.
  A verificação do token não substitui os testes HTTP nem a consulta do estado SQL.
- Nomes de serviço têm no máximo 46 caracteres, respeitando `user_id NVARCHAR(50)`.
  As ferramentas inicializam apenas a ligação `users`, sem arrancar a API completa.

O incremento PATCH corrige as ferramentas de transição sem alterar rotas, política
de acesso, configurações reais ou schema. A versão central actualiza também o
Swagger. O [roteiro operacional](docs/permissions-rollout.md) documenta a simulação,
gestão substituta, auditoria, renovação de tokens e ordem de publicação. Migrações
SQL validadas e aplicadas precedem a API; a activação exige claims e fluxos de
gestão verificados em teste. A aplicação às contas reais é uma operação separada.

## 2.1.0 — autorização coerente em validação

### Alterações

- Com `PERMISSIONS_ENFORCED=1`, os claims Clerk verificados `openldr.dashboards`,
  `patientData` e `admin` determinam as permissões, mantendo a verificação SQL
  da existência e do estado activo da conta em todos os pedidos protegidos de dados.
  O papel local deixa de bloquear uma autorização explícita neste modo.
- Pesquisas de pacientes e drill-downs TB com linhas individuais exigem dashboard
  e `patientData=true` antes de executar o serviço. A classificação desses
  pedidos é partilhada com a auditoria. Agregados VL não exigem dados de pacientes.
- Dicionários exigem um dashboard reconhecido; sugestões seguem a rota/família.
  Namespaces sem política e métodos de escrita não previstos são recusados.
- Tokens de serviço ficam ligados à linha activa `svc-NAME`, ao nome persistido
  e à lista `API_SERVICE_ACCOUNTS`. Só lêem relatórios e dicionários, mesmo que
  a linha tenha papel Admin; não enviam sugestões nem escrevem eventos/auditoria.
- Swagger e README passam a anunciar também as oito rotas de utilização/auditoria
  existentes na baseline, o login de serviço e as respostas 410 da gestão de
  contas no modo activo. Novas contas Clerk recebem `global`, como já implementado.

### Compatibilidade e activação

O incremento MINOR anuncia a política opcional e as APIs de utilização que ainda
não constavam das notas de versão. A opção continua desligada por omissão e
preserva os contratos dos papéis locais nesse modo. Esta entrega não altera
configurações, contas reais ou metadados Clerk.

Antes de activar a opção, preparar claims e renovar os JWT. Um claim `role`
não concede acesso e o Admin local não substitui `patientData` ou `admin`.
Mudanças Clerk afectam JWT renovados; a desactivação local tem efeito no pedido
seguinte, antes do cache. Clientes do modo activo têm de enviar um dashboard
reconhecido também para ler dicionários; contas de serviço deixam de escrever
visitas e sugestões. Gestão por `/auth/*` fica indisponível com 410 nesse modo,
como já previsto pelo código anterior.

O [plano de actualização](docs/update-plan-2026-11.md) separa a transição operacional
das contas e a validação real SQL Server em etapas seguintes. As migrações de
[desactivação](docs/user-deactivation.md) e de
[utilização/auditoria](tools/sql/2026-11-05-usage-tables.sql) continuam a preceder
a publicação. A revisão dos limites dos relatórios e do host Swagger permanece
nas respectivas etapas; a versão do código não afirma publicação em produção.

## 2.0.0 — preparada para validação

A versão anterior indicada pelo Swagger era `1.0.0`. Esta actualização reúne as
melhorias integradas em `izi`; a publicação em produção depende da validação da
migração em SQL Server de teste. O número identifica o código da API, sem afirmar
que esta versão já foi publicada em todos os ambientes.

### Alterações para os consumidores

- **Acesso por subdivisão:** os papéis persistidos `vl`, `dpi`, `tb_gx`, `tb_cl`
  e `ad` limitam o acesso aos relatórios correspondentes. `global` lê todas as
  subdivisões e `Admin` mantém os privilégios administrativos. Os dicionários
  partilhados exigem um papel de dashboard atribuído. A criação pública de contas
  não permite conceder privilégios administrativos. Consultar a
  [matriz de acesso](docs/access-control.md).
- **Login local:** usa username ou email e password verificada com bcrypt.
  A autenticação por sessões Clerk continua disponível. As permissões são
  determinadas pela conta persistida, não pelo papel declarado no JWT.
- **Desactivação de contas:** `DELETE /auth/delete` preserva a linha e o histórico,
  mantendo as permissões e o corpo HTTP 200 de sucesso anteriores. A repetição
  conserva a primeira data e não duplica a auditoria. Contas inactivas deixam de
  aparecer nas listas operacionais e não podem efectuar login. JWT API e Clerk
  anteriores são recusados no pedido protegido seguinte após o commit da
  desactivação. Uma identidade ausente ou inactiva recebe HTTP 401; uma conta
  activa sem privilégios recebe 403. Consultar o
  [contrato de desactivação](docs/user-deactivation.md).
- **Erros e cache:** relatórios e dicionários devolvem os códigos HTTP de erro
  efectivos. Respostas 5xx usam mensagem genérica e relatórios falhados não são
  guardados nem devolvidos como sucessos HTTP 200 pelo cache. Consultar o
  [contrato de erros e cache](docs/reporting-errors-and-cache.md).
- **Privacidade dos logs:** o diagnóstico dos relatórios conserva padrões de
  rota, códigos HTTP e classes de erro sem dados de pacientes, valores da query
  ou tracebacks. Consultar a [política de logs](docs/patient-log-privacy.md).

### Compatibilidade e publicação

O incremento para `2.0.0` reflecte alterações no contrato observável: permissões
por subdivisão, códigos HTTP de erro e remoção lógica. Os consumidores devem
rever o tratamento de 401/403/5xx e não assumir que uma remoção elimina a conta
fisicamente. Os caminhos dos endpoints existentes mantêm-se.

Ordem de publicação:

1. Validar a migração, a reaplicação e os testes em SQL Server de teste, seguindo
   o [guia de desactivação](docs/user-deactivation.md#testes-e-execução-no-ambiente-de-teste).
   Os 14 testes SQL Server continuam pendentes por falta de configuração desse
   ambiente; os testes locais não substituem esta validação.
2. Aplicar manualmente [001_add_user_is_active.sql](sql/auth/001_add_user_is_active.sql)
   e executar [002_verify_user_is_active.sql](sql/auth/002_verify_user_is_active.sql)
   **antes de publicar a nova versão da API**.
3. Publicar a API e reiniciar todos os workers, conforme o
   [guia de publicação](docs/user-deactivation.md). Confirmar o número `2.0.0`
   em `/apidocs/` e em `info.version` de `/apispec_1.json`, e validar os fluxos
   de autenticação e desactivação antes de disponibilizar a operação.

### Validação desta actualização

- Suite completa: **2 556 testes aprovados e 15 ignorados**, sem falhas. Dos
  ignorados, 14 dependem do SQL Server de teste e um já existia.
- Teste dedicado de geração do Swagger: **1 aprovado**.
- Verificação HTTP com o cliente Flask de teste: `/apispec_1.json` e `/apidocs/`
  respondem com 200; a especificação anuncia `2.0.0` e inclui as notas da versão.
  Confirmada a consistência com README e constante, mantendo o formato Swagger
  `2.0` e a interface Swagger UI `3`.

### Actualizações futuras

A fonte única da versão em execução é
[`API_VERSION`](utilities/api_version.py), utilizada pelo
[template Swagger](utilities/swagger.py). O valor `swagger: 2.0` identifica o
formato da especificação e `uiversion: 3` identifica a interface Swagger UI;
nenhum destes valores é a versão da OpenLDR API.

Em cada entrega, actualizar a constante, abrir uma entrada neste histórico e
actualizar a versão apresentada no [README](README.md). Usar `MAJOR.MINOR.PATCH`:
incrementar MAJOR para alterações incompatíveis do contrato, MINOR para
funcionalidades compatíveis e PATCH para correcções compatíveis. Actualizar
também o resumo visível no Swagger e os documentos afectados pela alteração.

Antes de integrar em `izi`, executar os testes adequados à alteração e
`python -m pytest tests/test_swagger_docstrings.py -q`, e confirmar a versão e
as notas em `/apispec_1.json` e `/apidocs/`. A validação e integração em `dev`
continuam sob responsabilidade do utilizador.
