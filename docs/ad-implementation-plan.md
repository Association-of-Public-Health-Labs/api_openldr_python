# Plano de implementação de doenças avançadas — AD

Estado: **preparação concluída; aguarda os indicadores do utilizador**.
Base técnica: contrato da API 2.1.5, [guia de módulos](module-integration.md)
e [roteiro de integração/publicação](release-checklist.md). Este plano não
regista endpoints, não concede permissões e não define fórmulas clínicas.

## Objectivo e estado actual

Implementar CrAg, TB-LAM e CD4 no [módulo AD](../hiv/ad/), com modelos,
serviços, controladores e rotas correspondentes aos indicadores que serão
partilhados. Entregar um conjunto pequeno de cada vez, validado e integrado
em `izi`, antes de começar o seguinte.

Já existem:

- [CrAg](../hiv/ad/crag/), [TB-LAM](../hiv/ad/tblam/) e
  [CD4](../hiv/ad/cd4/), com pacotes vazios para modelos/controladores/serviços;
- bind SQLAlchemy `ad`, configurado por `DB_HIV_AD`, e papel legado `ad`;
- pipeline autenticada, controlo de pacientes, cache, auditoria e testes comuns;
- [registo único de rotas](../utilities/route_registry.py) e
  [verificador de contrato](../tools/check_api_contract.py).

Ainda faltam os indicadores, tabelas/colunas/fontes confirmadas, resultados
de referência, filtros e decisões de acesso AD. O claim Clerk `ad` não é
reconhecido actualmente. Um bind configurado ou um papel reservado não torna
os dados nem os endpoints implementados.

## Informação a receber por indicador

Usar o [modelo de contrato](templates/indicator-contract.md). Para cada item:

| Campo | Informação necessária |
| --- | --- |
| Identificação | CrAg/TB-LAM/CD4, nome, finalidade e prioridade |
| Fonte | Base/schema/tabela/view, colunas e tipos; SQL/relatório de referência, se existir |
| Unidade | Pessoas, amostras ou testes; chaves, joins, duplicados e retestes |
| Regra | Inclusões/exclusões, categorias, numerador/denominador e arredondamento |
| Datas | Campo usado, fuso, janela e limites inclusivos/exclusivos |
| Filtros | Obrigatórios/opcionais, defaults, valores válidos e desagregações |
| Resposta | Campos/tipos, ordenação, NULL, vazio e paginação quando aplicável |
| Acesso | Agregado ou identificável; restrições de unidade/organização e consumidores |
| Referência | Exemplos agregados com filtros exactos e resultado esperado |

Para CD4, confirmar as unidades e os campos realmente existentes; para CrAg e
TB-LAM, confirmar a codificação dos resultados e o tratamento de repetidos ou
indeterminados. Limiares e elegibilidade virão dos indicadores aprovados.
Não enviar credenciais, nomes ou identificadores reais de pacientes.

## Entregas sequenciais

| Ordem | Branch proposta | Entrega | Critério de passagem |
| --- | --- | --- | --- |
| AD-01 | `docs/ad-indicator-contracts` | Inventário das fontes, contratos e prioridade do primeiro conjunto | Indicadores/regras/resultados aprovados pelo utilizador |
| AD-02 | `feat/ad-access-policy` | Política AD nos dois modos e preparação dos testes SQL | Sem ampliação implícita de acesso; casos positivos/negativos aprovados |
| AD-03 | `feat/ad-crag-first-indicators` | Primeiro conjunto CrAg completo, do modelo ao Swagger | Paridade de resultados, consultas nativas e autorização HTTP aprovadas |
| AD-04 | `feat/ad-tblam-first-indicators` | Primeiro conjunto TB-LAM completo | Mesmos controlos, com fixtures e contrato próprios |
| AD-05 | `feat/ad-cd4-first-indicators` | Primeiro conjunto CD4 completo | Unidades/regras e resultados de referência comprovados |

A ordem CrAg/TB-LAM/CD4 pode mudar após receber os indicadores. Cada linha
começa no `izi` validado mais recente. Se um módulo tiver muitos indicadores,
dividi-los em entregas adicionais, sem manter várias implementações pendentes.
Não criar antecipadamente as branches seguintes ou publicar controladores vazios.

AD-01 é documental e não altera a versão da API. Alterações compatíveis que
publiquem novas operações usam MINOR; correcções compatíveis usam PATCH.
A versão exacta será atribuída quando fechar o contrato da entrega.

## Política de acesso a fechar em AD-02

Proposta alinhada com o contrato actual, para validação antes de implementar:

- **Modo legado:** o papel `ad` lê os agregados AD; `global` e `Admin` conservam
  o alcance transversal previsto. Acesso identificável mantém restrições Admin.
- **Modo Clerk:** propor um dashboard `ad` comum aos três módulos. Exigir
  concessão explícita; o papel SQL `global` ou `Admin` não substitui o claim.
  Pacientes exigem dashboard AD e `patientData=true`; `admin=true` continua
  independente. Se forem necessários acessos separados aos três ensaios,
  rever a proposta antes de codificar a política.
- **Serviços:** propor recusa de AD até existir uma autorização específica.
  Acrescentar `ad` a `KNOWN_DASHBOARDS` não pode ampliar automaticamente o
  acesso dos serviços, que actualmente deriva dos dashboards conhecidos.
- **Migração de permissões:** não conceder AD em massa nem alterar restrições
  existentes. Rever a atribuição inicial, o inventário e o verificador de JWT;
  novas capacidades precisam de token renovado.

Rever em conjunto [papéis](../auth/roles.py),
[permissões](../utilities/permissions.py), ferramentas Clerk,
eventos/relatórios de utilização, classificadores de pacientes e Swagger.
Os testes devem impedir que uma conta autorizada apenas em VL/DPI/TB passe a
consultar AD, ou que um dashboard AD conceda administração/pacientes por si só.

## Organização técnica de cada módulo

| Camada | Responsabilidade | Entrega esperada |
| --- | --- | --- |
| Modelos | Mapear a fonte confirmada no bind correcto | Colunas/tipos/chaves verificados; sem presumir nomes da tabela |
| Serviços | Aplicar filtros e calcular os indicadores | Consultas parametrizadas, agregações e resultado determinístico |
| Controladores | Autenticar/autorizar, validar e responder | `run_reporting_endpoint`, respostas e privacidade existentes |
| Rotas | Expor os indicadores acordados | Caminhos/métodos e Swagger com exemplos sintéticos |
| Testes | Comparar referência e acesso | Fixtures sintéticas, motor real e pedidos HTTP |

Prefixos propostos: `/hiv/ad/crag/`, `/hiv/ad/tblam/`, `/hiv/ad/cd4/`.
Os nomes finais dos endpoints só serão fechados depois de receber os indicadores.
Não reservar agora endpoints genéricos que executem SQL ou aceitem nomes de
tabelas/colunas enviados pelo cliente.

Um futuro `hiv/ad/routes.py` reunirá os registos dos módulos já implementados;
entrará uma única vez no registo partilhado. Um controlador agregado não deve
devolver identificadores pessoais. Se houver pesquisas individuais, separar
o contrato e a classificação de pacientes para autorização, auditoria e cache.

## Testes necessários em cada entrega

1. **Contagem:** referência aprovada, vazio/NULL, duplicados, retestes,
   categorias e denominadores, com os mesmos filtros e estado da fonte.
2. **Datas/filtros:** fronteiras, datas inválidas, filtros desconhecidos e
   desagregações; erros antes de consultar a fonte.
3. **Acesso HTTP:** agregado autorizado, conta sem AD, sem token, inactiva e
   JWT anterior à desactivação; pacientes com/sem permissão e serviços.
4. **Cache/auditoria:** autorização antes de HIT, separação por filtros,
   preservação de histórico e ausência de dados identificáveis nos logs.
5. **SQL real:** mapeamento, Unicode, datas, resultados, plano e volume
   representativos no motor/versão efectivamente usados.
6. **Regressão:** verificador de contrato, testes dirigidos e suite completa;
   todos os casos ignorados devem ter justificação registada.

Os 25 casos SQL já existentes certificam contas/utilização, **não consultas
AD ainda inexistentes**. AD-02 deve preparar uma fixture opt-in, alvo vazio e
descartável e contas/amostras sintéticas para AD. Não reutilizar implicitamente
`DB_HIV_AD` ou credenciais da aplicação para criar/apagar tabelas em dados reais.
O plano e os limites de desempenho serão avaliados com volume acordado;
não definir um SLA arbitrário a partir das amostras de utilização da API.

## Integração, validação e publicação

Para cada entrega: branch isolada, diff revisto, resultados de referência,
testes aprovados, versão/documentos actualizados e merge local para `izi`.
O utilizador valida a API e determina a passagem a `dev` e ao próximo conjunto.
Preservar alterações da equipa e remover apenas worktrees concluídas e limpas,
mantendo commits/branches e configurações locais.

Se forem necessárias views, índices ou migrações novas, entregar SQL manual
compatível e testado, aplicado antes da versão que dele depende. A fase de
inventário não altera dados nem schemas. A reversão conserva contas/histórico
e usa uma API que respeite `is_active`.

## Depois de AD

Os reports EPTS entram numa fase separada, após validação dos conjuntos AD.
Usar o [inventário Metabase](module-integration.md): IDs/SQL/definições, filtros,
motor, acesso e amostras agregadas. As regras EPTS não serão inferidas dos
indicadores laboratoriais AD.

O próximo passo é receber os indicadores, completar AD-01 e fechar o primeiro
conjunto a implementar; não começar modelos/queries com campos ou fórmulas presumidos.
