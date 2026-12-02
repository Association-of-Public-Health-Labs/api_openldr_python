# Permissões e papéis de acesso

## Modo de autorização

Em ambos os modos, a API valida a assinatura do JWT e procura novamente a conta
identificada por `sub` na base SQL. A conta deve existir e estar activa antes
de qualquer consulta ou leitura do cache. O corpo do pedido e claims `role`
ou `user_id` adicionais não seleccionam a conta nem atribuem privilégios.

`PERMISSIONS_ENFORCED=1` activa a política Clerk. Sem esse valor exacto no
ambiente, a política dos papéis persistidos mantém-se. A configuração Flask
`PERMISSIONS_ENFORCED` prevalece nos testes. A activação é uma escolha explícita
de contrato e exige preparar as contas e os claims antes de mudar o ambiente.

## Política Clerk activa

O JWT de sessão Clerk verificado deve conter, por exemplo:

```json
{"openldr": {"dashboards": ["vl", "eid", "tb"], "patientData": false, "admin": false}}
```

Os quatro identificadores reconhecidos são `vl`, `eid`, `tb` e `ad`; `tb`
abrange GX e cultura, e `ad` abrange CD4, TB-LAM e CrAg. A capacidade AD foi
preparada na versão 2.1.6; a versão 4.0.0 publica os relatórios CD4 reorganizados e pacientes protegidos.
As restantes rotas clínicas AD ainda não estão publicadas.
Valores desconhecidos não concedem acesso. `patientData` e `admin`
exigem o booleano JSON `true`, não strings ou números. Cada capacidade é
independente: `admin=true` não concede dashboards nem acesso a pacientes.

| Operação | Permissão exigida com a política activa |
| --- | --- |
| GET de relatórios `/hiv/vl/*`, `/hiv/eid/*`, `/tb/gx/*`, `/tb/cultura/*`, `/hiv/ad/cd4/summary/*` | Respectivo dashboard |
| Pesquisas de pacientes e drill-downs TB com linhas individuais | Dashboard e `patientData=true` |
| Agregados VL por unidade sanitária | Dashboard `vl`, sem exigir `patientData` |
| GET de dicionários `/dict/*` | Pelo menos um dashboard reconhecido |
| POST de sugestões | Dashboard da rota; alias HIV aceita `vl`, `eid` ou `ad`, alias TB aceita `tb` |
| POST `/usage/events` | Utilizador Clerk com acesso ao dashboard indicado no corpo |
| Seis GET administrativos `/usage/*` e POST `/admin/audit` | Claim Clerk `admin=true` |
| Outras escritas e namespaces sem política | 403 antes da consulta |

O papel SQL é conservado para compatibilidade e apresentação; não é um segundo
limite às permissões Clerk neste modo. Assim, uma conta activa `user`/`global`
pode ler os dashboards atribuídos e, se autorizado, consultar pacientes, sem
ser promovida a `Admin`. Alterações do papel local não revogam permissões Clerk:
as alterações de permissões passam a valer quando o cliente recebe um novo JWT.
A desactivação SQL continua a recusar o JWT anterior no pedido seguinte.

Tokens HS256 pessoais são recusados com 401 neste modo. Uma conta de serviço
tem nome em `API_SERVICE_ACCOUNTS`, linha activa `user_id=svc-NAME` e `user_name=NAME`,
coincidentes com o token verificado. Pode ler relatórios agregados VL/EID/TB e
dicionários, mas não AD, pacientes, sugestões, eventos ou operações administrativas. Claims de
administração incluídos num token HS256 não elevam esses privilégios.

`SERVICE_DASHBOARDS` conserva explicitamente `vl`, `eid`, `tb`; não deriva de
`KNOWN_DASHBOARDS`. AD é recusado a serviços nos **dois modos**, mesmo com papel
SQL `global`/`Admin`. A migração inicial continua sem conceder AD. Um operador
deve atribuir `ad` explicitamente no Clerk e renovar o JWT; papel SQL ou
`admin=true` isolado não concede AD no modo activo. Ver o
[procedimento AD](permissions-rollout.md#ad-na-versão-216).

`/auth/users`, `/auth/create`, `/auth/update` e `/auth/delete` devolvem **410**,
inclusive sem token: a gestão passa para Clerk. Login de serviço e webhook
Svix continuam disponíveis. Os relatórios administrativos e a auditoria já
exigem o claim Clerk `admin` também com a opção desligada.

## Política dos papéis persistidos

Cada conta tem **um papel** no campo existente `User.role`. A atribuição de papéis
não promove automaticamente contas existentes. O estado independente `is_active`
exige a [migração de desactivação lógica](user-deactivation.md) antes da nova API.
Esta secção aplica-se quando `PERMISSIONS_ENFORCED` está desligado.

| Papel persistido | Relatórios permitidos | Gestão de utilizadores |
| --- | --- | --- |
| `vl` | Carga viral: `/hiv/vl/*` | Não |
| `dpi` | Diagnóstico infantil precoce: `/hiv/eid/*` | Não |
| `tb_gx` | GeneXpert: `/tb/gx/*` | Não |
| `tb_cl` | Cultura: `/tb/cultura/*` | Não |
| `ad` | Doenças avançadas: `/hiv/ad/*`; CD4 corrigido publicado, demais módulos futuros | Não |
| `global` | Todas as subdivisões de relatórios | Não |
| `Admin` | Todas as subdivisões, incluindo os acessos privilegiados existentes | Sim |
| `user` | Sem subdivisão atribuída | Não |

O nome do papel DPI é `dpi`; as rotas existentes continuam em `/hiv/eid/`.
Os nomes `tb_gx` e `tb_cl` também não alteram os URLs já usados pelas dashboards.
O CD4 tem relatórios de sumário/geografia/laboratório e três populações de pacientes; reservar o namespace não publica automaticamente
outros endpoints CrAg/TB-LAM ou dados individuais.

## Limites dos papéis de leitura

Os papéis das subdivisões e `global` dão acesso aos relatórios. Mantêm-se os
controlos Admin existentes para pesquisas de pacientes, agregados VL por unidade
sanitária (`facility_type=health_facility`) e drill-downs que devolvem dados
individuais. O papel `global` não gere contas nem atribui papéis.

Os seis endpoints `/dict/*` são partilhados pelas subdivisões: exigem token
válido e um papel atribuído, incluindo `ad`, `global` ou `Admin`. Já não são
públicos. Os endpoints de sugestões seguem o módulo da rota; os aliases
`/hiv/send-suggestion` e `/tb/send-suggestion` aceitam os papéis da respectiva
família, além de `global` e `Admin`.

O login, a verificação Svix do webhook e a documentação Swagger conservam os
seus mecanismos próprios. O Swagger continua a apresentar a documentação
completa; ver uma rota na documentação não concede acesso aos seus dados.

## Identidade e autorização

1. A API verifica a assinatura e validade do token Clerk ou do token da API.
2. O `sub` verificado identifica a conta local; um claim adicional `user_id`
   não selecciona outra conta.
3. A API confirma que a conta existe e está activa. A política desligada usa o
   papel persistido; a política activa usa os claims Clerk verificados.
4. A autorização é verificada **antes do cache e da consulta ao relatório**.
   Uma desactivação ou ausência da conta tem efeito no pedido seguinte, mesmo
   com o mesmo token e um relatório já em cache. Alterações de papel têm esse
   efeito na política desligada; permissões Clerk dependem da renovação do JWT.

Token ausente ou inválido, conta ausente ou inactiva nos relatórios/dicionários
dá 401; uma conta activa sem a autorização exigida pelo modo seleccionado
dá 403. Uma falha na consulta de
permissões dá 500 genérico, sem executar o relatório nem revelar SQL.

Os valores guardados são canónicos. A autorização não promove silenciosamente
valores legados como `admin`, `User` ou ` VL ` para um papel privilegiado.

## Atribuir ou alterar um papel

Na política desligada, apenas um operador activo cujo papel persistido seja exactamente `Admin` usa
`POST /auth/create` e `PUT /auth/update` para atribuir papéis. Estes endpoints
aceitam os valores da tabela, normalizando maiúsculas/minúsculas e espaços na
atribuição; valores desconhecidos são rejeitados com 400.

Para alterar o papel de uma conta existente sem substituir a password:

```http
PUT /auth/update
Authorization: Bearer <token de Admin>
Content-Type: application/json

{
  "user_id": "<identificador da conta>",
  "username": "<nome actual>",
  "first_name": "<primeiro nome>",
  "last_name": "<apelido>",
  "email": "<email actual>",
  "role": "dpi"
}
```

Omitir `password` e `confirm_password` em conjunto conserva o hash existente.
Para mudar a password, fornecer ambos com o mesmo valor não vazio. Os restantes
campos obrigatórios do endpoint de actualização continuam a ser exigidos.

Contas novas do Clerk recebem `global` (decisão de 2026-11-20): todos os
utilizadores vêem os painéis de CV, DPI e TB, sem dados de pacientes. Admin pode
depois restringir a uma subdivisão. Eventos assinados `user.updated`
actualizam o perfil, preservando o papel e a password administrados localmente.
Metadados de perfil não podem atribuir o papel SQL `Admin` nem mudar a subdivisão
persistida. No modo activo, as capacidades Clerk administradas pelo backend
continuam a ser a fonte de autorização, conforme a matriz acima.

## Login local e Clerk

Na política desligada, `POST /auth/login` aceita `username` ou `email` com a password local, verificada
pelo hash bcrypt. Se forem enviados ambos os identificadores, têm de corresponder
à mesma conta única. Um identificador ambíguo devolve 401; a API não escolhe a
primeira conta. A password não é aparada e admite até 72 bytes UTF-8. Entradas
inválidas devolvem 400, credenciais incorrectas 401 e falhas internas 500 genérico.
O token conserva o `sub` da conta; não atribui novos privilégios. Timestamp e
auditoria do login são confirmados na mesma transacção após a criação do token.

O login local não consulta o Clerk. A verificação de JWT Clerk RS256 e dos
webhooks Svix mantém-se independente. Novas contas Clerk recebem um segredo
local aleatório, sem usar o identificador público como password. Sessões e
actualizações de perfil mantêm o hash e o papel existentes. Contas legadas cuja
password era o próprio `user_id` precisam de uma password local atribuída por
Admin para usar este login. Com a opção activa, o login local é reservado às
contas de serviço autorizadas; utilizadores humanos autenticam-se pelo Clerk.

## Introdução em ambiente de validação

Na política desligada, antes de disponibilizar esta versão às dashboards, um Admin deve atribuir o
papel adequado a cada conta que ainda tenha `user`/`User` ou um valor legado.
Não converter todas as contas para `global`: isso concederia leitura transversal.
Validar uma conta por subdivisão, uma `global` e uma `Admin`, incluindo pedidos
à subdivisão permitida e a uma proibida. Não foram alterados dados reais nesta
implementação; a validação automatizada usa SQLite e tokens de teste.

Para a política activa, preparar claims `openldr` e renovar os tokens; validar
contas activas com papéis SQL diferentes, acesso permitido/proibido e pacientes
com/sem `patientData`. Confirmar serviços e o fluxo substituto de gestão antes
de activar a opção que retira os endpoints antigos. A migração operacional
Clerk segue agora o [roteiro de transição de contas](permissions-rollout.md),
incluindo simulação, preservação de restrições, verificação de claims e gestão
substituta. Os 25 casos SQL Server da Etapa 4 foram aprovados em 01/12/2026;
os resultados e limites estão no [guia SQL](sqlserver-validation.md).

Novos controladores de relatórios e dicionários devem usar
`run_reporting_endpoint`, que concentra autorização, parsing e respostas de erro.
Os seis GET de dicionários também usam esta pipeline, com uma única consulta ao
papel e sem cache. Outros auxiliares podem usar a combinação
`authenticate_request`/decorator autenticado. A política pura de caminhos não
instala um bloqueio global: um novo módulo precisa ser registado na política
e usar a pipeline autenticada, com testes de acesso. O
[contrato de erros e cache](reporting-errors-and-cache.md) descreve o comportamento
das respostas; a política seleccionada é sempre verificada antes de um HIT.
A [protecção dos logs de pacientes](patient-log-privacy.md) conserva os dados
das respostas Admin, evitando copiá-los para stdout ou diagnósticos de erro.

O fluxo geral continua `branch isolada -> testes -> izi`; a validação pessoal
e a integração em `dev` seguem a instrução do utilizador. O
[contrato público](api-contract.md) reúne os mecanismos e estados HTTP e o
[roteiro de publicação](release-checklist.md) define os controlos de cada entrega.
Para AD/EPTS, seguir a [integração de módulos](module-integration.md), sem
conceder capacidades ou publicar rotas antes de fechar a sua política.
