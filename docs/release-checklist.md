# Integração e publicação da API

Roteiro da versão **5.0.0**. O [contrato público](api-contract.md) e o
[plano](update-plan-2026-11.md) identificam os modos de permissões e o estado
das etapas. A publicação num servidor e qualquer push são operações separadas
da integração local de código.

## Uma entrega pequena de cada vez

1. Confirmar `izi` e o estado das alterações da equipa. Criar uma branch isolada
   para um único conjunto de indicadores ou uma correcção; registar o commit base.
2. Acordar o [contrato do indicador](templates/indicator-contract.md), incluindo
   exemplos agregados esperados e política de acesso, antes de consultar dados reais.
3. Implementar modelo, serviço, controlador e rotas seguindo a
   [orientação de módulos](module-integration.md). Registar o módulo na
   [lista partilhada](../utilities/route_registry.py), sem duplicar registos em testes.
4. Rever o diff e executar verificações dirigidas, contrato público e suite.
   Uma nova fonte/migração exige o respectivo ambiente real de teste.
5. Actualizar versão central, Swagger, README e changelog se a API mudar.
   PATCH: correcção compatível/configuração/documentação; MINOR: novas operações
   compatíveis; MAJOR: retirada obrigatória ou alteração incompatível. Um plano
   ou simples limpeza de worktrees não altera a versão da API.
6. Se `izi` avançar, incorporar e rever essas alterações na branch isolada;
   voltar a validar as áreas afectadas. Integrar localmente em `izi` após aprovação
   técnica. A validação pessoal e integração em `dev` seguem a instrução do utilizador.
7. Só remover a worktree concluída depois de confirmar commits integrados,
   ausência de trabalho pendente e preservação de configurações locais ignoradas.
   Manter as branches/histórico e a worktree principal.

## Verificação antes do merge

No checkout candidato, com o ambiente Python do projecto:

```powershell
python -m tools.check_api_contract
python -m pytest tests/test_api_contract_release.py tests/test_permission_consistency.py -q
python -m tools.validate_sqlserver_stage
python -m pytest -q -rs
git diff --check
```

O executor SQL exige as duas variáveis de teste e SQL Server 2014 vazio,
compatibilidade 120, conforme o [guia SQL](sqlserver-validation.md).
Um `.env` local não é carregado implicitamente. Casos SQL ignorados não
certificam a integração. Não usar `Utils` para executar a suite de base vazia.

Critérios de saída:

- [ ] Contrato: todas as operações efectivas documentadas, sem referências quebradas.
- [ ] Versão no código, Swagger, README e changelog coerente.
- [ ] Acesso autorizado e proibido; conta ausente/inactiva e token inválido.
- [ ] Pacientes com/sem autorização; cache não contorna a autenticação.
- [ ] Serviços nos dois modos; sem concessão implícita de capacidades novas.
- [ ] Migração/reaplicação, Unicode, datas e consultas na versão real do motor.
- [ ] Erros sem SQL, parâmetros, tokens, credenciais ou dados clínicos nos logs.
- [ ] Suite completa, casos ignorados explicados e configuração local fora do commit.
- [ ] Diff contra `izi` revisto e configuração da equipa preservada.

## Preparar homologação

Registar versão candidata, commit, operador, data, modo de permissões e versões
dos motores/fontes. Usar contas de teste e resultados agregados aprovados.
Confirmar acesso de leitura às fontes e escrita apenas à base de contas/auditoria
quando necessário; não copiar credenciais entre módulos por conveniência.

No processo do serviço configurar SQL/Clerk, segredo Flask forte, partes
autorizadas Clerk e serviço de email quando utilizado. Numa branch `dev` com
esta implementação, o Swagger selecciona automaticamente a homologação. Para
um pacote/contentor ou HEAD destacado, seleccionar explicitamente o perfil:

```text
OPENLDR_ENV=dev
```

Decidir explicitamente `PERMISSIONS_ENFORCED`. Só o valor `1` no ambiente activa
a política; activar depois de concluir a [transição de contas](permissions-rollout.md)
e verificar JWT renovados. Não activar o modo como teste improvisado em produção.
Confirmar que a gestão substituta Clerk está operacional antes de retirar a gestão antiga.

## Ordem de publicação

1. Guardar o artefacto/código anterior e confirmar backup e procedimento de
   recuperação da base com o responsável SQL.
2. **Antes da nova API**, aplicar/verificar manualmente em `Utils`:
   - [001_add_user_is_active.sql](../sql/auth/001_add_user_is_active.sql);
   - [2026-11-05-usage-tables.sql](../tools/sql/2026-11-05-usage-tables.sql);
   - [002_verify_user_is_active.sql](../sql/auth/002_verify_user_is_active.sql).
   Reaplicar os scripts idempotentes e confirmar estados/histórico preservados.
   Uma divergência de schema interrompe a publicação para revisão; não reparar
   automaticamente uma estrutura da equipa nem reactivar contas.
3. Preparar as contas/claims no ambiente alvo. A ferramenta de migração Clerk
   simula por omissão; alterações exigem aplicação explícita e inventário revisto.
4. Publicar a API candidata em homologação e reiniciar todos os workers.
   Usar Waitress/NSSM ou o servidor WSGI do contentor. O `debug=True` existente
   em execução directa é uma configuração local; não executar o servidor de
   desenvolvimento como serviço publicado.
5. Executar a validação manual abaixo e registar os resultados agregados.
6. Depois da validação pessoal, integrar em `dev` conforme autorizado. A passagem
   para produção repete a ordem de migrações, configuração, reinício e verificação,
   usando a branch de produção com esta versão (`master` ou alias documentado)
   ou `OPENLDR_ENV=prod`. O perfil publica `https,http`; overrides explícitos
   continuam disponíveis quando o ambiente necessitar de outro host/esquema.

A versão 5.0.0 não acrescenta uma migração: consolida o contrato, a configuração
da documentação e as verificações de integração sobre os scripts já validados.
Prepara a capacidade humana AD explícita, mantendo serviços/migração inicial
sem AD. Atribuir permissões apenas às contas aprovadas e renovar os JWT,
conforme o [procedimento AD](permissions-rollout.md#ad-na-versão-216).
Publica os 42 GET [CD4 no padrão de produção](cd4-api.md). Confirmar o bind AD e leitura de
`dbo.CD4`, sem criar/alterar a fonte. Testar período e série mensal com conta
AD de teste e dados de referência; comparar datas independentes e resultados CD4FinalResult.
Actualizar os consumidores CD4 para os relatórios com datas internas fixas,
retirando selectores antigos. Validar província vazia/todas, locais sem eventos,
laboratórios, meses, análise/validação e as unidades registos/utentes.
Validar pacientes com/sem patientData, paginação e auditoria antes da integração.
Conservar a ordem das migrações anteriores antes da API e reiniciar os workers.
VL 4.1.0 acrescenta [seis relatórios por amostra/equipamento](vl-test-dimensions.md):
validar SAT/descrição, aliases, outros/vazios/inconsistentes e conservação
das contagens, incluindo todo o último dia. Preservar Admin legado por US.

CD4 5.0.0 altera os dois [relatórios de motivos de rejeição](cd4-rejection-groups.md).
Adaptar o consumidor aos grupos e `source_reasons`; os campos antigos são
representativos. Comparar a soma com rejected_samples e o detalhe com cada
grupo, testar NULL/vazios, outros, locais sem eventos e filtros de laboratório.
Pacientes continuam com motivos originais. Confirmar Swagger 5.0.0 após reinício.

## Validação manual no modo escolhido

| Caso | Resultado esperado |
| --- | --- |
| `/apispec_1.json` e `/apidocs/` | 200, versão e host/esquemas do ambiente |
| Relatório permitido para conta activa | 200 e resultado conhecido |
| Mesmo relatório sem dashboard/papel necessário | 403, sem executar a consulta |
| Conta sem `patientData` no modo activo | Agregado permitido; linhas identificáveis 403 |
| Conta com dashboard e `patientData=true` | Apenas os pacientes autorizados |
| `admin=true` sem dashboards/pacientes | Relatórios administrativos permitidos; sem concessão de dados clínicos |
| Serviço no modo activo | Relatórios/dicionários permitidos; pacientes, sugestões, eventos e administração recusados |
| Gestão de contas no modo activo | Quatro operações devolvem 410, inclusive sem token |
| Gestão legada com modo desligado | JWT local; não Admin 403; Admin autorizado |
| Desactivar conta sintética | Linha/histórico preservados; login e JWT anteriores recusados |
| Repetir desactivação | Mesma primeira data e apenas um evento de alteração |
| Outra conta activa | Continua a autenticar-se e a consultar o que lhe é permitido |
| Seis relatórios de utilização | Período/filtros válidos e totais conhecidos; filtros inválidos 400 |
| Auditoria administrativa | Autor do JWT, histórico consultável; não altera por si as permissões Clerk |
| Renovar token Clerk após alterar permissões | Novas capacidades no token; conta SQL continua a ser verificada |

Testar desactivação e repetição apenas com contas sintéticas previstas para esse
fim; não remover contas reais para demonstrar o fluxo. Validar também o webhook
com configuração Svix do ambiente, sem partilhar o segredo ou os tokens.

## Reversão

Conservar schema e histórico. A versão anterior escolhida para reversão deve
respeitar `is_active`; não regressar a uma API que aceite contas desactivadas.
Não remover a coluna, tabelas de auditoria ou índices para reverter apenas código.
Reiniciar todos os workers e confirmar novamente conta activa e JWT recusado.
Desligar `PERMISSIONS_ENFORCED` muda a matriz de acesso e não é uma reversão
automática. Registar e rever essa mudança separadamente, incluindo o regresso
das operações legadas de gestão.
