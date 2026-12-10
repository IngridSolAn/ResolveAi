# Proteção de dados e governança do ResolveAI

**Status:** proposta inicial para validação; não é política aprovada nem parecer
jurídico.

**Escopo:** aplicação ResolveAI, integração GLPI, importação CSV e indexação
RAG.

**Revisão:** validar com o controlador dos dados, encarregado de dados,
Segurança da Informação e responsáveis pelo GLPI antes de uso em produção.

## 1. Objetivo e princípios

O ResolveAI deve tratar dados de chamados somente para apoiar a triagem e a
consulta de histórico técnico. A ferramenta produz recomendações; a decisão
permanece com uma pessoa autorizada. O uso deve observar finalidade,
necessidade, transparência, segurança, prevenção e responsabilização, conforme
as políticas da organização e a legislação aplicável, incluindo a LGPD quando
pertinente.

Este documento descreve controles pretendidos e o estado identificado no
código. A presença de um controle parcial não significa que o sistema esteja
pronto ou certificado para produção.

## 2. Inventário preliminar de dados

| Fluxo | Dados tratados | Finalidade | Persistência observada |
|---|---|---|---|
| Importação CSV local | ID, título, descrição e colunas opcionais, como status, data e solução | Visualizar e pesquisar chamados no aplicativo local | A importação cria um DataFrame para a sessão; não há gravação explícita do CSV no código examinado. Confirmar logs, temporários e configuração do ambiente Streamlit. |
| Análise pelo GLPI | ID, título, descrição e entidade do chamado | Gerar diagnóstico e sugerir setor, impacto, urgência, prioridade e SLA | O plugin encaminha os campos ao backend. O provedor é configurável: Ollama local (padrão), Claude via Anthropic ou modo offline. |
| Decisões de recorrência | ID do chamado, chave, classificação, ator, justificativa, evidência, setor, ativo e período | Registrar decisões de manutenção/recorrência | SQLite nas tabelas `recurrence_decisions` e `audit_events`. A evidência fica na decisão; o payload de auditoria guarda apenas classificação e chave de recorrência. |
| Notificações | ID do chamado, setor, gestor, prioridade, motivo e prazo de SLA | Apoiar o acompanhamento de chamados de alta prioridade | SQLite na tabela `notifications`; inclui o valor informado para o gestor, quando fornecido por um chamador confiável. |
| Indexação RAG | Título, descrição, soluções, acompanhamentos, ID do chamado, entidade e data de modificação | Recuperar referências de chamados solucionados/fechados | Coleção persistente Chroma e arquivo local de watermark. O processo lê uma réplica GLPI com credencial somente leitura e indexa texto livre. |

Descrições, soluções, acompanhamentos, justificativas e evidências são campos de
texto livre: podem conter nomes, contatos, credenciais, dados de clientes,
informações de saúde ou outros dados pessoais/sensíveis não previstos no
esquema. O ResolveAI não deve assumir que esses campos contêm apenas informação
técnica.

## 3. Fluxos e limites de confiança

1. **CSV:** o usuário carrega o arquivo no Streamlit; os dados são validados e
   apresentados para pesquisa local. A aplicação não indica, por si só, a
   classificação de acesso do arquivo nem o prazo de descarte da sessão.
2. **GLPI:** o navegador chama um endpoint PHP do plugin. O endpoint verifica a
   sessão e o acesso de leitura ao chamado antes de encaminhar título e
   descrição e entidade ao `RESOLVEAI_API_URL`. A URL é configurada no ambiente
   do PHP. `RESOLVEAI_API_TOKEN` é opcional: se não estiver configurado no
   backend, as rotas que dependem dele não exigem autenticação.
3. **RAG:** `backend/app/index.py` lê uma réplica GLPI, seleciona chamados
   solucionados/fechados com solução, transforma texto e grava documentos no
   Chroma. O plugin envia a entidade do chamado e a busca usa esse identificador
   como filtro. Validar que o valor vem sempre do chamado autorizado no GLPI e
   que o processo de indexação não permite acesso cruzado entre entidades.
4. **Provedor de IA:** Ollama é executado localmente por padrão. Se
   `RESOLVEAI_LLM=claude`, o texto do chamado e os casos recuperados são enviados
   à API Anthropic; confirmar contrato, região, retenção e subprocessadores antes
   de habilitar com dados reais.

O provedor, a região de processamento, os operadores/suboperadores, os
contratos aplicáveis e os fluxos de rede implantados precisam ser confirmados
no ambiente real. Não foi possível inferi-los apenas pelo repositório.

## 4. Controles mínimos propostos

### Acesso e segregação

- Manter o controle de acesso ao chamado no GLPI. Proteger `/audit`,
  `/notifications`, `/recurrences/decisions` e `/notifications/*/mark-sent` com
  `RESOLVEAI_ADMIN_TOKEN`; os endpoints administrativos ficam desativados se
  esse token não estiver configurado. Configurar e guardar esse token como
  segredo.
- O Kill Switch (`/admin/killswitch`, `/activate` e `/deactivate`) também exige
  `RESOLVEAI_ADMIN_TOKEN`. A ativação cria um arquivo persistente no volume
  `backend_data`, bloqueando `/analyze` com HTTP 503 antes de chamar a IA.
  `RESOLVEAI_KILLSWITCH=true` mantém o bloqueio ativo mesmo após remover o
  arquivo; a variável é apropriada para configurar o bloqueio no ambiente, mas
  alterações no container podem exigir sua recriação.
- Definir `RESOLVEAI_API_TOKEN` em ambos os lados (GLPI e backend) para exigir
  autenticação em `/analyze` e `/feedback`; sem token, o backend aceita essas
  chamadas sem bearer token.
- Restringir consultas e resultados RAG às entidades e permissões efetivas do
  usuário; testar explicitamente cenários multi-entidade.
- Separar permissões de operador, gestor, administrador e auditor. Conceder
  contas de serviço somente leitura no GLPI quando a função exigir leitura.
- A conta usada por `app.index` deve receber somente `SELECT` nas tabelas
  consultadas pelo conector: `glpi_tickets`, `glpi_itilsolutions` e
  `glpi_itilfollowups`. Não conceder acesso a `glpi_users`, `glpi_configs`,
  permissões globais ou operações de escrita. Exemplo, após criar a conta:

  ```sql
  GRANT SELECT ON glpi.glpi_tickets
    TO 'resolveai_reader'@'backend-host';
  GRANT SELECT ON glpi.glpi_itilsolutions
    TO 'resolveai_reader'@'backend-host';
  GRANT SELECT ON glpi.glpi_itilfollowups
    TO 'resolveai_reader'@'backend-host';
  ```

- Restringir rede, volumes, arquivos SQLite/Chroma, backups e credenciais a
  operadores autorizados. Usar TLS entre componentes fora de uma rede local
  confiável.

### Minimização e uso de IA

- Enviar somente os campos necessários à finalidade autorizada.
- Antes de indexar ou enviar texto livre a um serviço externo, remover ou
  mascarar identificadores e segredos que não sejam necessários. A regra deve
  ser testada com dados representativos e ter tratamento definido para casos
  em que a remoção não seja confiável.
- O backend mascara padrões reconhecidos de CPF, CNPJ, e-mail, telefone
  brasileiro, IPv4 privado, senhas rotuladas e nomes informados em campos
  explícitos antes da indexação, recuperação RAG e envio à IA. A saída da IA
  também passa pelo mascaramento; referências a chamados que não vieram do RAG
  são substituídas. O mascaramento usa padrões e não reconhece todo nome ou
  segredo escrito sem rótulo; não deve ser tratado como anonimização garantida.
- O título e a descrição da API têm limites de 1.000 e 50.000 caracteres.
  O conector remove conteúdo HTML oculto, comentários e caracteres Unicode
  invisíveis antes da indexação. O prompt usa `<chamado_atual>` e
  `<historico_rag>` com conteúdo escapado e os declara como dados não
  confiáveis. Um detector bloqueia a análise antes da IA quando encontra
  padrões conhecidos no chamado ou em um documento recuperado. Essa lista é
  complementar; não substitui isolamento nem instruções do sistema.
- A resposta usa schema estrito, limites de tamanho e no máximo dez passos;
  campos inesperados são rejeitados. O guardrail bloqueia vazamentos do prompt,
  nomes de variáveis secretas e consultas SQL, mascara dados reconhecidos e
  remove links e imagens antes da resposta ao GLPI. Referências a chamados que
  não vieram do RAG são substituídas.
- A telemetria e os logs de erro não devem registrar o corpo do chamado. Para
  falhas de análise, registrar somente o ID do chamado e o tipo do erro.
- O mascaramento não remove documentos antigos do Chroma automaticamente.
  Antes de reindexar dados já existentes, recriar a coleção e o estado de
  sincronização seguindo o procedimento operacional aprovado.
- Não usar dados de chamados para treinamento de modelos ou finalidade
  secundária sem aprovação, transparência e base legal documentadas. A opção
  Claude exige validação específica do tratamento pela Anthropic.
- Antes de habilitar um provedor externo, aprovar previamente região,
  retenção pelo provedor, subprocessadores, uso para treinamento, controles de
  exclusão e contrato de tratamento de dados.
- Manter a revisão humana das sugestões e não executar ações ou publicar
  respostas automaticamente com base apenas na saída do modelo.

### Retenção e descarte

- Definir prazos distintos para CSV/sessão, documentos RAG, watermark,
  decisões operacionais, notificações e trilhas de auditoria.
- Até a aprovação desses prazos, não configurar exclusão automática que possa
  apagar registros necessários; restringir o acesso e não ampliar a retenção
  por conveniência.
- O RAG precisa de processo documentado para refletir correções e exclusões
  feitas no GLPI, inclusive remoção de documentos vetoriais e cópias de backup.
- Toda rotina de descarte deve registrar execução e resultado sem copiar o
  conteúdo eliminado para o próprio log.

### Auditoria, transparência e incidentes

- Registrar acessos administrativos, consultas relevantes, exportações,
  alterações de configuração, decisões humanas e operações de descarte com
  ator, data/hora, ação e justificativa quando apropriado.
- Proteger os registros contra alteração indevida, limitar quem pode consultá-
  los e evitar incluir conteúdo integral do chamado quando metadados bastarem.
- Informar aos usuários internos quais dados são usados, para qual finalidade,
  quais componentes os recebem e como solicitar correção ou revisão.
- Integrar o ResolveAI ao processo institucional de resposta a incidentes:
  contenção, preservação de evidências, avaliação de impacto, escalonamento ao
  encarregado e comunicações exigidas pela organização.

## 5. Lacunas observadas no repositório

- `/audit`, `/notifications` e as ações de recorrência exigem o token
  administrativo; a autenticação de `/analyze` e `/feedback` continua opcional
  se `RESOLVEAI_API_TOKEN` não for configurado.
- A aplicação registra a decisão e a justificativa em SQLite. A evidência é
  armazenada na decisão de recorrência; o payload separado de auditoria contém
  somente classificação e chave de recorrência.
- Não há política nem mecanismo de retenção/descarte para SQLite, notificações,
  auditoria ou índice Chroma.
- O mascaramento do RAG usa padrões e não detecta todo nome ou segredo sem
  rótulo. Documentos vetoriais já indexados antes da proteção não são apagados
  automaticamente e precisam de reindexação controlada. A consulta é filtrada
  pela entidade enviada pelo plugin; confirmar a origem autorizada e testar
  isolamento entre entidades.
- Não há, no código examinado, fluxo para atender pedidos de acesso, correção
  ou eliminação de dados de ponta a ponta.
- O token administrativo é compartilhado e não comprova o papel de gestor de
  cada pessoa. O backend ainda não vincula `actor` à identidade autenticada do
  GLPI nem aplica segregação de funções por usuário.
- A decisão de recorrência exige o token administrativo compartilhado, mas o
  campo `actor` vem no corpo da requisição; o backend não comprova a identidade
  individual nem o papel de gestor informado. Não usar essa rota para decisões
  reais de gestores até integrar identidade e autorização do GLPI.
- Não há evidência no repositório sobre localização dos dados, gestão de
  backups, monitoramento de acesso a volumes, avaliação de fornecedor ou
  processo de resposta a incidentes.

As lacunas acima são observações do código e da documentação disponíveis; a
implantação pode ter controles externos que ainda precisam ser inventariados.

## 6. Papéis de governança propostos

- **Controlador/responsável pelo GLPI:** organização que define finalidades,
  base legal, transparência, retenção e atendimento aos titulares. Confirmar a
  entidade responsável formalmente.
- **Dono do produto ResolveAI:** aprova finalidade, campos, usuários, critérios
  de qualidade e mudanças de uso.
- **Encarregado e Jurídico/Privacidade:** validam bases legais, avisos,
  avaliação de riscos e resposta a solicitações/incidentes.
- **Segurança da Informação/Operações:** controla identidades, segredos, rede,
  logs, backups, atualizações e resposta técnica.
- **Gestor de chamados:** valida decisões operacionais sugeridas e justifica
  decisões de recorrência ou manutenção.
- **Auditoria interna:** verifica acessos, trilhas, aderência aos prazos e
  eficácia dos controles, sem alterar decisões auditadas.

Uma mesma pessoa pode acumular funções apenas quando a segregação necessária e
os conflitos de interesse tiverem sido avaliados.

## 7. Decisões necessárias antes de produção

| Decisão | Responsável sugerido | Estado |
|---|---|---|
| Identificar controlador, encarregado e dono de cada conjunto de dados | Privacidade/Jurídico e negócio | Pendente |
| Confirmar finalidades, base legal e aviso de privacidade aplicável | Controlador e Privacidade/Jurídico | Pendente |
| Definir prazos de retenção por classe de dado, inclusive auditoria e RAG | Controlador, Jurídico e Segurança | Pendente |
| Definir campos proibidos e regra de mascaramento para texto livre | Segurança, Privacidade e suporte | Pendente |
| Confirmar perfis, autorização por endpoint e isolamento multi-entidade | Dono do produto e Segurança | Pendente |
| Confirmar ambiente, localização, backups, operadores e fornecedores externos | Operações e Privacidade/Jurídico | Pendente |
| Aprovar procedimento de direitos dos titulares e de incidentes | Encarregado e Segurança | Pendente |
| Testar descarte, exclusão no índice RAG e restauração de backup | Operações e auditoria | Pendente |

## 8. Critérios de liberação

Não liberar para produção com dados reais até que os itens pendentes acima
tenham responsáveis e decisões registradas; os endpoints estejam protegidos;
as regras de acesso por chamado/entidade tenham testes; os prazos de retenção e
descarte estejam implementados e verificados; e os processos de transparência,
solicitações e incidentes estejam aprovados pela organização.

## 9. Referências internas

- Integração e requisitos GLPI: [`glpi/plugins/resolveai/README.md`](glpi/plugins/resolveai/README.md)
- Rotas da API: [`backend/app/main.py`](backend/app/main.py)
- Persistência de auditoria, decisões e notificações:
  [`backend/app/ticket_manager.py`](backend/app/ticket_manager.py)
- Indexação GLPI e RAG: [`backend/app/index.py`](backend/app/index.py),
  [`backend/app/connectors/glpi.py`](backend/app/connectors/glpi.py) e
  [`backend/app/knowledge/chroma.py`](backend/app/knowledge/chroma.py)
- Importação local de CSV: [`src/importacao.py`](src/importacao.py) e
  [`app.py`](app.py)