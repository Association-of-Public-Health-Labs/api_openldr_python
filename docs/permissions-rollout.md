# Transição das contas e permissões Clerk

Regras introduzidas em 2.1.1, preservadas em 2.1.4, Etapa 2 do
[plano](update-plan-2026-11.md). A Etapa 1 foi validada
pelo utilizador em 24 de Novembro de 2026. A opção `PERMISSIONS_ENFORCED` continua
desligada por omissão; esta entrega prepara a sua activação, sem modificar contas
ou configurações reais. A [matriz de acesso](access-control.md) define os dois modos.

## Ordem de publicação

1. Preparar SQL Server 2014 descartável e credenciais de teste. Validar as
   migrações de [contas](../sql/auth/001_add_user_is_active.sql) e
   [utilização/auditoria](../tools/sql/2026-11-05-usage-tables.sql), incluindo
   reaplicação. A Etapa 4 registou 25 casos SQL aprovados em 01/12/2026;
   consultar o [guia SQL](sqlserver-validation.md) para repetir no alvo explícito.
2. Aplicar e verificar as migrações no destino **antes da nova versão da API**.
   Não alterar `is_active=0` numa reaplicação. Esta etapa não acrescenta SQL.
3. Publicar a versão mantendo o modo anterior, reiniciar os workers e confirmar
   a versão candidata actual no Swagger. As ferramentas usam a configuração do processo/INI; o Python
   não carrega `.env` automaticamente. Confirmar que Clerk e SQL pertencem ao
   mesmo ambiente antes de executar o inventário.
4. Simular e rever as atribuições abaixo. Aplicar metadados apenas após rever o
   inventário desse ambiente. Configurar o claim, renovar JWT e verificar acesso
   HTTP de controlo. Confirmar webhooks, gestão de contas e auditoria.
5. Só então activar `PERMISSIONS_ENFORCED=1`, reiniciar todos os workers e executar
   a matriz manual. Contas humanas usam Clerk; as quatro operações antigas de
   gestão devolvem 410. Não activar se a equipa ainda depender dessas operações.

Os testes locais desta entrega não substituem SQL Server real nem a validação
da instância Clerk. A aplicação de metadados reais requer uma operação específica
após revisão; não foi executada nesta etapa. O fluxo Git termina em `izi`; o
utilizador valida pessoalmente a API e integra em `dev`.

## Inventário e atribuições

[migrate_permissions.py](../tools/migrate_permissions.py) lê apenas `user_id`,
`role` e `is_active`, incluindo contas inactivas. Inicializa exclusivamente o
bind `users`; não cria tabelas, não escreve SQL e não arranca a aplicação principal.
Exige as configurações `CLERK_API_URL`, `CLERK_SECRET_KEY` e da base `users` do
ambiente escolhido. `--db-environment` aceita `cdr` (omissão), `local` ou `cloud`.
`is_active` deve já existir, ou a ferramenta termina sem escrever no Clerk.

Criar um ficheiro local `admins.txt`, com os emails principais aprovados, um por
linha; linhas vazias e comentários `#` são ignorados. Pode estar vazio. Não guardar
segredos, inventários reais ou listas pessoais no Git. O inventário contém emails
e identificadores e deve ficar no circuito operacional autorizado.

```powershell
python -m tools.migrate_permissions --admins admins.txt --db-environment cdr
```

Sem `--apply`, não existem PATCH nem escritas SQL. O relatório apresenta o ID,
email principal, papel SQL, estado e notas:

| Estado | Tratamento |
| --- | --- |
| `to_migrate` | Conta SQL activa, Clerk não bloqueado e nenhuma chave de permissão; propõe atribuição inicial |
| `ready` | As três chaves válidas já existem e há pelo menos um dashboard; não reescreve |
| `restricted` | Lista de dashboards vazia, com flags booleanas válidas; conserva a restrição |
| `malformed_permissions` | Chaves parciais/tipos inválidos/dashboard desconhecido; revisão manual, sem reparação automática |
| `missing_local_account` | Não existe conta SQL correspondente; sem concessões, corrigir o provisionamento autorizado |
| `inactive_local_account` | Conta SQL inactiva; sem concessões nem reactivação |
| `clerk_blocked` | Conta Clerk `banned` ou `locked`; sem concessões |

`ready` descreve os metadados, não comprova o JWT, estado de sessão ou acesso HTTP.
`restricted` pode ainda ter `admin=true`; as capacidades são independentes.
`legacy_role_preserved` assinala `user` ou um papel não canónico, sem o alterar.

Para contas elegíveis, a atribuição inicial segue a decisão existente: dashboards
`["vl","eid","tb"]` para todos; `patientData=true` apenas se o papel SQL for
exactamente `Admin`; `admin=true` apenas para emails aprovados, principais,
verificados e únicos no inventário. Um email secundário não autoriza administração.
`Admin` SQL, por si só, não dá administração Clerk. Esta atribuição inicial pode
alargar o acesso de um papel legado: rever expressamente cada conta antes de aplicar.

Uma única chave existente, mesmo `admin=false`, impede a atribuição inicial.
Metadados parciais exigem uma decisão explícita no backend administrativo Clerk;
não apagar chaves para contornar a revisão. Reaplicar conserva permissões retiradas.

Após rever a simulação no ambiente de teste:

```powershell
python -m tools.migrate_permissions --admins admins.txt --db-environment cdr --apply
```

A ferramenta relê a conta Clerk imediatamente antes de cada PATCH. Recusa a
escrita se as permissões tiverem mudado, a conta estiver bloqueada ou o email
que receberia administração deixar de ser o principal verificado. Envia apenas
as chaves geridas, através do endpoint dedicado de metadados, cujo PATCH faz
[merge dos campos, incluindo os aninhados](https://clerk.com/docs/reference/backend/user/update-user-metadata).
Não copia metadados de perfil antigos para o pedido.

O inventário SQL é uma fotografia por execução. GET e PATCH Clerk não são uma
transacção com comparação atómica: evitar alterações concorrentes de permissões
durante a operação e repetir o inventário após mudanças. A API continua a verificar
`is_active` em cada pedido, mesmo que a conta seja desactivada durante a migração.
As contas elegíveis são processadas independentemente; um bloqueio de revisão não
impede a aplicação às restantes. Uma falha não desfaz PATCH já concluídos.

| Código de saída | Significado |
| --- | --- |
| 0 | Simulação/aplicação concluída sem bloqueios detectados |
| 1 | Falha de escrita ou alteração detectada antes do PATCH; rever e repetir |
| 2 | Configuração/leitura local ou inventário Clerk inválido/indisponível |
| 3 | Revisão necessária: conta ausente, permissões malformadas ou administração não confirmada |

Não tratar 0 como autorização automática para activar. Contas inactivas, bloqueadas
e restrições válidas podem ser decisões intencionais; validar com o responsável.
Para conceder administração a uma conta já configurada, simular a reparação
explícita; adicionar `--apply` apenas depois de rever:

```powershell
python -m tools.migrate_permissions --admins admins.txt --grant-admin operador@example.test
```

A reparação exige conta activa, as três chaves válidas e email principal verificado
único. Escreve apenas `admin=true`. Repetir não volta a escrever. Numa conta nova
e elegível, a mesma opção integra a atribuição inicial numa única escrita.

## Simulação sintética entregue

O teste [de transição](../tests/test_permissions_rollout.py) substitui Clerk por
respostas sintéticas e usa SQLite. Exemplo equivalente de decisões:

| Conta sintética | Estado SQL/metadados | Resultado esperado |
| --- | --- | --- |
| `user_nova` | Activa, `global`, sem permissões | Propõe os três dashboards; pacientes/administração falsos |
| `user_legada` | Activa, `user`, sem permissões | Mesma proposta, nota de papel legado; papel SQL conservado |
| `user_restrita` | Activa, dashboards vazios e flags falsas | Sem escrita, inclusive após reaplicar |
| `user_parcial` | Activa, apenas `admin=false` | Sem escrita, revisão necessária |
| `user_inactiva` | Inactiva, `Admin` | Sem concessões nem reactivação |
| `user_ausente` | Apenas Clerk | Sem concessões, revisão do provisionamento |
| `user_operador` | Activa, email aprovado mas não verificado | Administração não concedida, revisão necessária |

Os testes cobrem também duplicados, falhas de leitura/escrita, alteração entre
inventário e PATCH, preservação dos restantes metadados e reparação explícita.
Não se trata de um inventário de contas reais.

Na execução desta amostra com sete contas, a simulação produziu três propostas
iniciais e três bloqueios de revisão (permissões parciais, conta SQL ausente e
email administrativo não verificado), com **zero PATCH e zero escritas SQL**:

```text
Clerk users: 7; planned writes: 3; review blockers: 3
  admin: -
  patientData: -
Dry run: nothing was written. Use --apply only after reviewing this inventory.
Exit: 3; PATCH: 0; SQL writes: 0
```

## Claims e renovação dos JWT

No Clerk, configurar o token de sessão para transportar o objecto `openldr` a
partir dos três campos de `public_metadata`. Exemplo na configuração de claims:

```json
{
  "openldr": {
    "dashboards": "{{user.public_metadata.dashboards}}",
    "patientData": "{{user.public_metadata.patientData}}",
    "admin": "{{user.public_metadata.admin}}"
  }
}
```

Seguir a [configuração oficial de tokens de sessão](https://clerk.com/docs/guides/sessions/customize-session-tokens)
e conferir os tipos do JWT emitido: array de strings e booleanos JSON, sem
strings `"true"`. Não copiar todo o perfil para o JWT. `unsafe_metadata` pode
ser escrito pelo utilizador e não é fonte de autorização; as permissões devem
ser administradas pelo backend em
[public metadata](https://clerk.com/docs/guides/users/extending).

Depois de alterar metadados, obter um JWT novo, por exemplo
`await window.Clerk.session.getToken({skipCache: true})`, conforme a
[renovação documentada pelo Clerk](https://clerk.com/docs/guides/sessions/force-token-refresh).
Não colocar JWT reais em commits, logs ou argumentos da linha de comandos.
Guardar temporariamente num ficheiro de acesso restrito, verificar logo e removê-lo:

```powershell
python -m tools.check_clerk_token token.txt --permissions --require-dashboard vl
python -m tools.check_clerk_token token-admin.txt --permissions --require-admin
python -m tools.check_clerk_token token-pacientes.txt --permissions --require-dashboard vl --require-patient-data
```

O verificador confirma assinatura RS256, emissor, validade e configuração de
origens antes de validar as três chaves. Ausência/tipos inválidos dão saída 1;
argumentos inválidos dão 2. Dashboards vazios e flags falsas são estruturalmente
válidos, mas falham uma capacidade requerida. Nunca imprime o token. Não consulta
SQL nem certifica acesso a uma rota: testar HTTP separadamente. JWT antigos podem
conservar permissões até serem renovados/expirarem. A desactivação SQL tem efeito
no pedido protegido seguinte, antes do cache.

## AD na versão 2.1.6

A API reconhece `ad` no array `openldr.dashboards`, comum a CD4/TB-LAM/CrAg.
Isto preparou a autorização em 2.1.6; a versão 4.0.0 publica
[relatórios CD4 e pacientes protegidos](cd4-api.md). A migração
inicial mantém `["vl","eid","tb"]`, incluindo para papéis SQL `ad`, `global`
ou `Admin`; não concede a nova capacidade automaticamente nem substitui
permissões existentes. O inventário aceita uma concessão AD explícita e válida.

No fluxo administrativo autorizado do Clerk, rever os metadados actuais e
acrescentar `ad` apenas às pessoas aprovadas, conservando os outros dashboards,
`patientData`, `admin` e metadados da equipa. Uma concessão restrita pode ser:

```json
{"dashboards":["ad"],"patientData":false,"admin":false}
```

O exemplo é só a secção de permissões, não uma instrução para substituir todos
os metadados. A alteração de SQL `role` não altera os claims Clerk. Depois,
renovar o JWT pelo procedimento anterior e validar sem expor o token:

```powershell
python -m tools.check_clerk_token token-ad.txt --permissions --require-dashboard ad
```

O verificador não consulta SQL nem prova autorização HTTP. Validar o acesso
real nos relatórios CD4 publicados, incluindo as três populações de pacientes com/sem permissão. `patientData` e `admin` continuam
independentes. Serviços mantêm VL/EID/TB e AD é recusado nos dois modos, mesmo
com papel SQL Admin. A conta activa é verificada em cada pedido, antes do cache.
Não foram alterados metadados ou permissões reais durante AD-02.

## Gestão de contas depois dos 410

- **Criar:** criar a identidade Clerk pelo fluxo administrativo autorizado e
  confirmar webhook Svix `user.created` ou `session.created` e linha SQL activa
  `global`. Campos `role` do perfil/pedido não atribuem Admin. No modo activo,
  atribuir depois as permissões Clerk; o papel `global` sem claim não basta.
- **Actualizar:** gerir perfil em Clerk e conferir `user.updated`. Mantém hash,
  papel e estado locais; contas inactivas são excluídas da pesquisa operacional
  e o evento de perfil devolve 404 sem as reactivar. Atribuir/revogar permissões
  apenas pelo backend administrativo, depois renovar os JWT.
- **Desactivar:** remover a identidade em Clerk e confirmar entrega assinada de
  `user.deleted`. A API actualiza `is_active=0`, preserva a linha/histórico e
  regista `user_deactivated`, alvo, autor `clerk` e data na mesma transacção.
  Repetir conserva a primeira data e não duplica essa auditoria. Retirar apenas
  dashboards ou bloquear sessões Clerk não equivale a desactivar imediatamente SQL.
- **Falha de webhook/suspensão urgente:** usar o procedimento operacional do
  serviço existente abaixo, com um Admin SQL activo, e verificar o resultado.
  Não activar a política sem testar a entrega/repetição dos webhooks e este
  acesso operacional. Não existe endpoint de reactivação automática.
- **Auditoria:** manter o registo do operador nas alterações Clerk. Depois de
  cada alteração administrativa confirmada, o cliente autorizado pode registar
  `POST /admin/audit` com `action`, `target_user_id` e `changes`, usando o JWT
  humano `admin=true`. Esse endpoint regista a alteração; não a aplica no Clerk.
  A migração CLI não autentica um autor nem escreve esta auditoria automaticamente.
  Consultar o histórico SQL apenas pelos fluxos autorizados; não apagar tombstones
  nem filtrar o histórico por actividade da conta.

Exemplo de procedimento no host autorizado, substituindo os IDs de teste por IDs
confirmados e escolhendo o ambiente correcto. Usa o serviço existente com verificação
de Admin SQL, preservando a transacção de desactivação e a autoria:

```python
from auth.auth_service import delete_user_service
from tools.permission_readiness import users_app

app = users_app("cdr")
with app.app_context():
    result = delete_user_service("user_alvo_teste", current_user="user_admin_sql_activo")
    if result.get("status") == "error" or isinstance(result.get("status"), int):
        raise RuntimeError("Desactivação não confirmada; rever o estado e a auditoria")
```

Este código exige acesso operacional ao host/base e identidade Admin confirmada;
não é uma nova rota HTTP. Não usar `current_user=None` fora do webhook. Uma conta
com apenas claim Clerk `admin=true` não substitui o Admin SQL deste procedimento.

Contas de serviço usam [create_service_account.py](../tools/create_service_account.py):
`python -m tools.create_service_account tb-dashboard`. O nome tem até 46 caracteres,
minúsculas/dígitos/hífens e começa por letra. O comando escreve apenas na base
`users` configurada em `cdr`, guarda bcrypt e mostra o segredo uma vez. Configurar
`API_SERVICE_ACCOUNTS` e reiniciar os workers. Duplicados, incluindo contas inactivas,
são recusados sem alterar o estado. Confirmar login, relatórios/dicionários 200 e
pacientes/escritas/administração 403; não guardar o segredo na documentação.

## Validação manual e reversão

Em teste, confirmar uma conta humana nova e outra legada activa, JWT com e sem
dashboard, pacientes com/sem capacidade, administração independente, serviço
autorizado e as quatro respostas 410. Exercitar criação, actualização de perfil,
remoção repetida e recusa do JWT anterior; outra conta activa deve continuar a
ler relatórios. Confirmar o histórico e a auditoria, incluindo falhas de entrega.
Repetir a simulação não pode repor uma permissão retirada manualmente.

Antes de activar, guardar as decisões e a configuração anterior com acesso
restrito. Não desfazer a migração SQL nem apagar histórico. Se necessário,
republicar uma versão que respeite `is_active`. Desligar a opção muda a política
para papéis SQL e pode alargar/reduzir acessos; exige revisão dessa matriz e
reinício dos workers. A ferramenta não restaura automaticamente permissões nem
metadados anteriores; qualquer correcção no Clerk é explícita, revista e auditada.
