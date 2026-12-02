# Contrato público da OpenLDR API

Contrato consolidado da versão **5.0.0**, a partir da Etapa 5 do
[plano de actualização](update-plan-2026-11.md). Os caminhos e métodos efectivos
estão no Swagger, em `/apispec_1.json` e `/apidocs/`. Ambos são públicos; a
visibilidade da documentação não concede acesso aos dados.

## Rotas publicadas e registo

O [registo partilhado](../utilities/route_registry.py) é usado pela aplicação,
pela suite e pelo verificador de contrato. Nesta entrega são **215 operações**
em **215 caminhos**, incluindo 42 GET CD4 e os seis novos relatórios VL por amostra/equipamento. EPTS permanece pendente.

| Grupo | Caminho | Contrato complementar |
| --- | --- | --- |
| Carga viral | `/hiv/vl/*` | Swagger, controladores e [testes por amostra/equipamento](vl-test-dimensions.md) |
| Diagnóstico infantil precoce | `/hiv/eid/*` | O papel legado continua a chamar-se `dpi` |
| CD4 / doenças avançadas | `/hiv/ad/cd4/{summary,facilities,laboratories,patients}/*` | [Contrato CD4](cd4-api.md) |
| TB GeneXpert | `/tb/gx/*` | Inclui drill-downs identificáveis protegidos |
| TB cultura | `/tb/cultura/*` | Usa o dashboard Clerk `tb` |
| Dicionários | `/dict/*` | Autenticação obrigatória |
| Sugestões | Aliases HIV/TB terminados em `/send-suggestion` | [Sugestões](suggestions.md) |
| Login, contas e webhook | `/auth/*` | Mecanismos distintos descritos abaixo |
| Utilização e auditoria | `/usage/*`, `/admin/audit` | [Relatórios de utilização](usage-reports.md) |

O [módulo AD](../hiv/ad/) publica CD4 por período/mês e drill-down autorizado.
A versão 4.0.0 alinha CD4 com sumário/geografia/laboratório e retira
selectores de datas, idade e desagregação dos requests CD4. A localização
determina o drill-down; datas pertencem aos serviços. Província vazia inclui
todas as províncias da fonte, com zero quando não há movimento. Resultado: CD4FinalResult.
Esta quebra de contrato afecta só CD4; consumidores devem seguir o guia actualizado. O papel legado
`ad` e a capacidade Clerk `ad` aplicam-se ao namespace AD.
Exige concessão explícita; a migração inicial e os serviços mantêm apenas
VL/EID/TB. Serviços não podem consultar AD em nenhum dos modos. TB-LAM/CrAg e
indicadores clínicos ainda não estão publicados. O CD4 inicial conta registos
laboratoriais e resultados numéricos; não representa pedidos de rastreio EPTS.
EPTS ainda não tem namespace, bind ou permissão definidos. A
[integração de módulos](module-integration.md) estabelece os próximos passos.

A versão 5.0.0 altera apenas os dois relatórios CD4 `rejection_reasons/`:
uma linha por família/local, valores representativos nos campos antigos e
pares originais em `source_reasons`. Usar `rejection_group` como chave.
Ver [mapa e adaptação dos consumidores](cd4-rejection-groups.md). Datas,
requests, permissões e linhas de pacientes mantêm-se.

## Autenticação e dois modos de autorização

Nos pedidos de dados, `Authorization: Bearer <token>` transporta um JWT
verificado. O `sub` identifica uma conta SQL que deve existir e estar activa,
antes do cache e das consultas. Desactivar a conta recusa os JWT anteriores no
pedido seguinte. A API não fornece um endpoint local de renovação; a renovação
de sessão Clerk é feita no Clerk e não substitui a verificação da conta SQL.

| Operação | `PERMISSIONS_ENFORCED` desligado | `PERMISSIONS_ENFORCED=1` |
| --- | --- | --- |
| Relatórios | Papel SQL canónico da subdivisão, `global` ou `Admin` | Dashboard no claim Clerk verificado |
| Pacientes e drill-downs identificáveis | Restrições Admin existentes | Dashboard e `patientData=true` |
| Dicionários | Papel atribuído | Pelo menos um dashboard reconhecido |
| GET administrativos e auditoria | Clerk `admin=true` | Clerk `admin=true` |
| Login local humano | Username/email e password local | Recusado com 401 genérico |
| Serviço autorizado | Política legada do papel persistido | Apenas relatórios agregados e dicionários |
| Gestão legada `/auth/users`, `/auth/create`, `/auth/update`, `/auth/delete` | JWT local Flask-JWT e permissões existentes | 410 antes da autenticação; gestão em Clerk |

Com a política activa, o papel SQL não é um segundo limite às capacidades Clerk.
`admin=true` não concede dashboards nem pacientes. Exemplos de claims de sessão:

```json
{"openldr":{"dashboards":["vl"],"patientData":false,"admin":false}}
```

```json
{"openldr":{"dashboards":["vl","eid","tb"],"patientData":true,"admin":true}}
```

O segundo exemplo representa três concessões explícitas, não uma promoção
automática. Valores desconhecidos e booleanos apresentados como strings não
concedem acesso. Alterações das permissões Clerk exigem um JWT renovado;
desactivação SQL tem efeito no pedido seguinte com o mesmo JWT.
Ver [matriz de acesso](access-control.md) e [transição Clerk](permissions-rollout.md).

### Login e webhook não usam Bearer

- `POST /auth/login` verifica credenciais locais com bcrypt. No modo activo,
  apenas nomes configurados em `API_SERVICE_ACCOUNTS`, associados à conta
  activa `svc-NAME`, podem obter tokens locais de serviço.
- `POST /auth/clerk` exige `svix-id`, `svix-timestamp` e `svix-signature`, com
  assinatura e frescura verificadas antes de processar o corpo. Não emite JWT.
- Gestão legada de contas usa JWT local HS256 de Flask-JWT. Um token Clerk
  RS256 nessa rota não substitui o token local; pode devolver 422 no modo legado.
  Com a opção activa, prevalece o 410 de retirada.

Não colocar tokens, passwords ou dados de pacientes em exemplos partilhados.

## Oito operações de utilização e auditoria

| Método e caminho | Acesso e comportamento |
| --- | --- |
| `POST /usage/events` | Conta activa; no modo activo exige dashboard do corpo e recusa serviços; 204 mesmo se a escrita do evento falhar |
| `GET /usage/summary/` | Clerk `admin=true`; compara com período anterior de igual duração |
| `GET /usage/active_users_by_month/` | Clerk `admin=true`; todos os dashboards, agrupados por mês |
| `GET /usage/by_dashboard/` | Clerk `admin=true`; todos os dashboards |
| `GET /usage/top_users/` | Clerk `admin=true`; `limit` 1–100, omissão 10 |
| `GET /usage/top_pages/` | Clerk `admin=true`; `limit` 1–100, omissão 5 |
| `GET /usage/patient_access/` | Clerk `admin=true`; histórico autorizado de acessos |
| `POST /admin/audit` | Clerk `admin=true`; autor obtido do JWT; falha de gravação devolve 500 |

Os seis GET exigem `interval_dates`, datas UTC inclusivas e o máximo configurado
de dias (366 por omissão). Apenas os dois rankings aceitam `limit`.
Os agrupamentos mensal e por dashboard não aceitam filtro `dashboard`.
As regras completas, limites SQL e os formatos das respostas estão no
[contrato de utilização](usage-reports.md); não generalizar esses limites a
outros relatórios sem verificar o seu contrato próprio.

## Estados HTTP e preservação do contrato

| Estado | Significado |
| --- | --- |
| 200 / 204 | Resultado autorizado / escrita sem corpo, segundo a operação |
| 400 | Parâmetros ou corpo inválidos |
| 401 | Credenciais/JWT inválidos ou conta ausente/inactiva nos fluxos protegidos |
| 403 | Identidade activa sem a permissão necessária |
| 404 | Recurso/caminho inexistente, quando aplicável |
| 410 | Gestão de contas retirada com a política Clerk activa |
| 422 | Erro de JWT local nos endpoints legados Flask-JWT |
| 500 | Falha interna; relatórios usam mensagem genérica, sem SQL nem parâmetros |

Os corpos históricos de autenticação e de relatórios não são iguais; esta
etapa não os uniformiza nem renomeia campos. A remoção continua a responder
segundo o contrato existente, mas preserva a linha, a primeira data e o histórico.
Relatórios falhados não entram no cache como sucesso. Acesso a pacientes
continua sujeito a autorização mesmo num HIT. Logs usam padrões de rota e
classes de erro, sem dados identificáveis ou mensagens SQL.
Ver [desactivação](user-deactivation.md), [erros/cache](reporting-errors-and-cache.md)
e [privacidade](patient-log-privacy.md).

## Swagger por ambiente

O perfil é escolhido **no arranque**, lendo a branch deste checkout. A leitura
suporta `.git` normal e ficheiro `gitdir` de worktrees, sem executar Git nem
procurar outros repositórios ancestrais. Reiniciar a API depois de mudar a branch;
o checkout de destino deve conter esta implementação.

| Branch / perfil | Host | Esquemas, pela ordem publicada |
| --- | --- | --- |
| `izi` / local | `localhost:5000` | `http,https` |
| `dev` / homologação | `dev.openldr.org.mz` | `https,http` |
| `master` / produção; aliases `main`, `prod`, `production` | `api.openldr.org.mz` | `https,http` |

Precedência:

1. `SWAGGER_HOST` / `SWAGGER_SCHEMES`, quando preenchidos, substituem só o campo indicado.
2. `OPENLDR_ENV=izi|dev|prod` escolhe explicitamente o perfil, sem ler Git.
   Aceitam-se também `local`/`test`, `development` e `production`/`master`/`main`.
3. Sem perfil explícito, usar a branch exacta da tabela. Branches de trabalho,
   HEAD destacado, metadados ausentes/inválidos ou inacessíveis usam `izi`.

Em instalações ZIP, contentores ou checkout destacado, configurar `OPENLDR_ENV`
para o ambiente publicado; não depender do fallback local. Não se usa o host
de pedidos ou headers encaminhados para escolher produção.

O host explícito aceita nome/IP e porta opcional, sem esquema, caminho ou
credenciais. Valores vazios mantêm o perfil seleccionado. Perfil/overrides
inválidos são recusados sem repetir os seus valores. São opções do processo,
não do INI; Python não carrega `.env` automaticamente. O operador deve fornecer
o ambiente ao serviço e reiniciar todos os workers; Compose só fornece essas
variáveis ao contentor quando explicitamente configurado. As opções alteram a
documentação, não os binds SQL, permissões, portas WSGI ou certificados TLS.

## Verificação reutilizável

```powershell
python -m tools.check_api_contract
```

Código 0 exige Swagger JSON/UI 200, versões coerentes, paridade de caminhos e
métodos, referências locais resolvidas, autenticação documentada, estados de
gestão/utilização e classificação pela política de permissões activa. Qualquer
falha devolve código 1. A ferramenta não abre SQL nem contacta Clerk/Metabase.

Esta verificação não é uma certificação OpenAPI completa nem prova que um
controlador novo chama a pipeline autenticada. Exige também testes HTTP
positivos/negativos, comparação de indicadores e validação SQL real, segundo o
[roteiro de publicação](release-checklist.md).
