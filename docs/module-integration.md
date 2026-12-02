# Próximas integrações: AD e EPTS

Preparação da Etapa 5. Esta orientação não publica endpoints nem concede
permissões novas. Seguir o [contrato público](api-contract.md) e o
[roteiro de integração/publicação](release-checklist.md), com uma entrega
pequena, validada e integrada de cada vez.

O [plano específico AD](ad-implementation-plan.md) detalha a recepção dos
indicadores, as branches sequenciais e a implementação por camadas antes de
avançar para os restantes reports EPTS. O
[inventário recebido](ad-dashboard-indicators.md) e a
[proposta HTTP](ad-endpoint-plan.md) orientam os endpoints AD; os indicadores
clínicos de AD já precisam das fontes EPTS durante esta fase.

## Estado verificado

| Área | Existe | Falta antes de publicar |
| --- | --- | --- |
| AD | [42 relatórios CD4 e pacientes protegidos](cd4-api.md) em 4.0.0, bind `ad`/`DB_HIV_AD`, política AD explícita e testes SQL nativos; [SQL candidato](../sql/ad/README.md) dos outros ensaios | Aceitar CD4 inicial e implementar TB-LAM/CrAg; fechar fontes clínicas |
| EPTS | Reports actualmente no Metabase, segundo o utilizador | URL/IDs, consultas, filtros, motor/fonte, resultados de referência e política de acesso |

Não foram recebidos IDs/SQL de reports EPTS nesta preparação. Não existe
conector Metabase configurado no repositório. A referência e as primeiras
prioridades devem ser fornecidas para a fase EPTS, sem passwords nem linhas
identificáveis. Não pressupor que a fonte EPTS usa SQL Server 2014: o motor,
a versão e o driver devem ser identificados no inventário.

## Sequência proposta

1. **AD-01 — fontes e acesso:** inventariar CrAg, TB-LAM e CD4, acordar um
   primeiro indicador pequeno e fechar a política AD nos dois modos.
2. **AD-02 — CrAg:** implementar e validar o primeiro conjunto acordado;
   comparar os resultados esperados antes de integrar em `izi`.
3. **AD-03 — TB-LAM:** repetir o mesmo processo com contrato e fixtures próprios.
4. **AD-04 — CD4:** repetir o processo, explicitando unidades e interpretação
   dos campos da fonte, sem importar regras de outro ensaio por analogia.
5. **EPTS-01 — inventário Metabase:** seleccionar 1–3 reports e fechar a fonte,
   filtros, resultados de referência e regras de acesso.
6. **EPTS-02 — primeiro report:** migrar um report de cada vez, comprovar
   paridade e integrar antes de iniciar o seguinte.

A ordem CrAg/TB-LAM/CD4 é uma proposta conforme os módulos indicados pelo
utilizador; a disponibilidade dos dados e a prioridade validada podem alterá-la.
Não acumular implementações destas fases na branch da Etapa 5.

## Contrato antes do código

Copiar o [modelo de indicador](templates/indicator-contract.md) para um documento
da entrega e preencher fontes/colunas, unidade de contagem, filtros, datas,
deduplicação, resultado vazio, permissões e exemplos agregados esperados.
Guardar decisões e SQL de referência sem credenciais nem dados de pacientes.

Para AD, distinguir número de amostras, testes e pessoas; definir a data usada,
retestes, resultados negativos/positivos/indeterminados e campos em falta.
Para CD4, identificar os campos/unidades realmente disponíveis e os cortes
solicitados. Limiares clínicos, elegibilidade e denominadores devem vir do
contrato aprovado e da fonte de referência; esta preparação não os inventa.

## Implementar um módulo AD

Usar [TB GeneXpert](../tb/gxpert/) como referência arquitectural e os auxiliares
comuns de autorização, parâmetros, respostas e cache. Cada módulo mantém:

- `models/`: mapeamento explícito para a fonte, usando o bind `ad` existente
  apenas depois de verificar que corresponde à origem escolhida;
- `services/`: consultas parametrizadas e agregações, sem montar SQL com
  filtros enviados pelo cliente;
- `controllers/`: parsing/validação e `run_reporting_endpoint` antes da consulta;
- `routes.py`: caminhos/métodos estáveis e documentação Swagger completa.

Namespaces propostos, **ainda sem rotas registadas**:

| Módulo | Prefixo proposto |
| --- | --- |
| CrAg | `/hiv/ad/crag/` |
| TB-LAM | `/hiv/ad/tblam/` |
| CD4 | `/hiv/ad/cd4/` |

Um agregador AD poderá reunir os três registos em `hiv/ad/routes.py` e entrar
uma única vez na [lista partilhada](../utilities/route_registry.py). A aplicação,
os testes e o verificador Swagger passam então a usar o mesmo registo.
Não adicionar rotas vazias com 200, valores fictícios ou consultas genéricas
para sinalizar um módulo como implementado.

## Permissões AD: fechar antes da primeira rota

O papel persistido `ad` e o prefixo legado já existem em
[auth/roles.py](../auth/roles.py), e a política Clerk conhece VL/EID/TB/AD, com AD explícito e sem serviços.
Adicionar uma rota não instala automaticamente a pipeline de autenticação.

Na entrega de acesso AD, rever em conjunto:

1. Identificador de dashboard AD e relação com `global`/`Admin` no modo legado.
   No modo Clerk, manter capacidades independentes e exigir concessão explícita.
2. [Permissões](../utilities/permissions.py): dashboards conhecidos, prefixos,
   classificação de pacientes, sugestões e contas de serviço. Expandir
   `KNOWN_DASHBOARDS` pode ampliar capacidades de serviços; decidir isso
   explicitamente em vez de herdar acesso a AD por acidente.
3. [Migração/readiness Clerk](../tools/permission_readiness.py),
   [migração de permissões](../tools/migrate_permissions.py) e
   [verificação de tokens](../tools/check_clerk_token.py): preservar restrições
   existentes e exigir token renovado. Não distribuir a capacidade nova em massa.
4. [Eventos](../usage/controller.py) e [relatórios de utilização](../usage/reports.py):
   aceitar/filtrar o dashboard AD depois da decisão de acesso, preservando histórico.
5. Swagger, documentação e testes de uma conta AD autorizada, outra sem AD,
   pacientes com/sem `patientData`, conta inactiva e serviço permitido/recusado.

`admin=true` continua sem conceder automaticamente AD nem pacientes. Enquanto
não houver política implementada, o verificador de contrato recusa operações
novas sem classificação e a política activa mantém namespaces desconhecidos
sem acesso. O teste da política pura não substitui pedidos HTTP reais.

## Inventariar cada report EPTS no Metabase

| Campo | Informação necessária |
| --- | --- |
| Identificação | ID/URL da pergunta, dashboard de origem, título e responsável |
| Fonte | Base/motor/versão, tabelas/views, ligações e permissões de leitura |
| Consulta | SQL nativo ou definição da pergunta gráfica, modelos e snippets dependentes |
| Filtros | Parâmetros do dashboard e da pergunta, tipos, defaults e variáveis `{{...}}` |
| Datas | Campo temporal, fuso, fronteiras inclusivas/exclusivas e actualização da fonte |
| Contagem | Unidade, joins, duplicados, exclusões, denominadores e arredondamento |
| Resultado | Colunas/tipos, ordenação, NULL, vazio e exemplos agregados aprovados |
| Segurança | Organizações/unidades permitidas, identificadores pessoais e perfis consumidores |
| Evidência | Mesma janela e filtros na origem/API, totais esperados, tolerâncias justificadas |

A restrição de acesso no Metabase não passa automaticamente para a API.
Escolher o namespace EPTS e o claim/papel necessários antes da primeira rota;
não reutilizar `vl`, `ad` ou `global` apenas para evitar essa decisão.

A preferência de desenho é implementar o contrato aprovado sobre a fonte de
dados identificada, com consultas parametrizadas e credencial de leitura.
Se for necessário consumir o próprio Metabase, acordar primeiro esse contrato,
a autenticação, os limites e a disponibilidade; não criar um proxy genérico de
IDs de perguntas nem expor chaves/tokens ao cliente. Escolher um bind separado
apenas quando a origem exigir; não alterar agora os sete binds existentes.

## Critérios de integração de cada indicador/report

- Resultado coincidente com a referência na mesma janela, filtros e estado da fonte.
- Amostras vazias, NULL, retestes/duplicados e fronteiras temporais cobertos.
- Filtros inválidos rejeitados antes da consulta; tipos e tamanho da resposta definidos.
- Pedidos HTTP autorizados/recusados nos dois modos, serviços e JWT de conta inactiva.
- Cache separado por filtros relevantes; autorização verificada antes de HIT.
- Nenhum dado identificável em logs, fixtures partilhadas ou falhas.
- Execução na versão real do motor, plano e volume representativos, sem truncagem de dados.
- `python -m tools.check_api_contract`, testes dirigidos e suite completa aprovados.
- Versão/documentos actualizados, merge local para `izi` e validação pessoal antes do próximo conjunto.
