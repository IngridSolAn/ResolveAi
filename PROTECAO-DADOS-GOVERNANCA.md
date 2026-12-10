# Proteção de dados e governança do ResolveAI

**Status:** proposta inicial para validação; não é política aprovada nem parecer
<<<<<<< HEAD
jurídico.  
**Escopo:** aplicação ResolveAI, integração GLPI, importação CSV e indexação
RAG.  
=======
jurídico.

**Escopo:** aplicação ResolveAI, integração GLPI, importação CSV e indexação
RAG.

>>>>>>> port/resolveai-governance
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

<<<<<<< HEAD
## 2. Inventário preliminar de dados
=======
## 2. Marco legal e acompanhamento regulatório

Esta seção é uma referência operacional, não um parecer jurídico. A organização
responsável pelo tratamento deve confirmar a aplicabilidade das normas, as
bases legais e as obrigações específicas com o Jurídico e o encarregado de
proteção de dados.

### Lei Geral de Proteção de Dados Pessoais (LGPD)

A Lei nº 13.709/2018 aplica-se ao tratamento de dados pessoais, inclusive em
meios digitais. Chamados, descrições, soluções, prompts e registros podem
conter dados pessoais ou dados pessoais sensíveis, mesmo quando esses campos
não fazem parte do esquema formal do ResolveAI.

Para este sistema, a governança deve:

- documentar finalidade, necessidade e base legal para cada fluxo; não presumir
  consentimento nem legítimo interesse como base adequada. Dados pessoais
  sensíveis exigem a avaliação das hipóteses específicas do art. 11;
- observar os princípios do art. 6º, especialmente finalidade, adequação,
  necessidade, transparência, segurança, prevenção, não discriminação e
  responsabilização;
- manter registro das operações de tratamento e avaliar a necessidade de
  Relatório de Impacto à Proteção de Dados Pessoais (arts. 37 e 38);
- definir como atender os direitos dos titulares previstos no art. 18 e avaliar
  o direito de solicitar revisão previsto no art. 20 quando uma decisão que
  afete interesses for tomada unicamente com base em tratamento automatizado;
- avaliar medidas de segurança e resposta a incidentes (arts. 46 e 48), além
  das condições para eventual transferência internacional de dados (art. 33),
  antes de habilitar provedores externos.

O ResolveAI deve permanecer assistivo: a pessoa responsável precisa poder
avaliar e rejeitar as recomendações. Essa salvaguarda não substitui a análise
jurídica sobre a aplicação do art. 20 nem as demais obrigações do controlador.

### PL nº 2.338/2023 — marco legal da inteligência artificial

Na consulta às fontes oficiais em 09/12/2026, o Senado registra a aprovação do
projeto e seu envio à Câmara em 17/03/2025. A Câmara registra a proposição
aguardando parecer de relator na Comissão Especial sobre Inteligência
Artificial. Portanto, o PL é acompanhado como proposta legislativa e não deve
ser apresentado neste documento como lei vigente. O controlador e o dono do
produto devem acompanhar sua tramitação e reavaliar esta governança se houver
aprovação, sanção ou regulamentação aplicável.

Fontes oficiais:

- [Lei nº 13.709/2018 — texto atualizado (Câmara dos Deputados)](https://www2.camara.leg.br/legin/fed/lei/2018/lei-13709-14-agosto-2018-787077-normaatualizada-pl.html)
- [PL nº 2.338/2023 — tramitação no Senado Federal](https://www25.senado.leg.br/web/atividade/materias/-/materia/157233)
- [PL nº 2.338/2023 — tramitação na Câmara dos Deputados](https://www.camara.leg.br/proposicoesWeb/fichadetramitacao?idProposicao=2487262)

## 3. Inventário preliminar de dados
>>>>>>> port/resolveai-governance

| Fluxo | Dados tratados | Finalidade | Persistência observada |
|---|---|---|---|
| Importação CSV local | ID, título, descrição e colunas opcionais, como status, data e solução | Visualizar e pesquisar chamados no aplicativo local | A importação cria um DataFrame para a sessão; não há gravação explícita do CSV no código examinado. Confirmar logs, temporários e configuração do ambiente Streamlit. |
<<<<<<< HEAD
| Análise pelo GLPI | ID, título e descrição do chamado | Sugerir setor, impacto, urgência, prioridade e SLA | O plugin encaminha os campos ao backend. O classificador atual é baseado em regras; não foi encontrado envio desse endpoint a um provedor de modelo de IA. |
| Decisões de recorrência | ID do chamado, chave, classificação, ator, justificativa, evidência, setor, ativo e período | Registrar decisões de manutenção/recorrência | SQLite nas tabelas `recurrence_decisions` e `audit_events`. O evento de auditoria também armazena o payload integral recebido. |
| Notificações | ID do chamado, setor, gestor, prioridade, motivo e prazo de SLA | Apoiar o acompanhamento de chamados de alta prioridade | SQLite na tabela `notifications`; inclui nome/e-mail informado para o gestor, quando fornecido. |
| Indexação RAG | Título, descrição, soluções, acompanhamentos, ID do chamado, entidade, status e data de modificação | Recuperar referências de chamados solucionados/fechados | Coleção persistente Chroma e arquivo local de watermark. A indexação inclui texto livre de soluções e acompanhamentos. |
=======
| Análise pelo GLPI | ID, título, descrição e entidade do chamado | Gerar diagnóstico e sugerir setor, impacto, urgência, prioridade e SLA | O plugin encaminha os campos ao backend. O provedor é configurável: Ollama local (padrão), Claude via Anthropic ou modo offline. |
| Decisões de recorrência | ID do chamado, chave, classificação, ator, justificativa, evidência, setor, ativo e período | Registrar decisões de manutenção/recorrência | SQLite nas tabelas `recurrence_decisions` e `audit_events`. A evidência fica na decisão; o payload de auditoria guarda apenas classificação e chave de recorrência. |
| Notificações | ID do chamado, setor, gestor, prioridade, motivo e prazo de SLA | Apoiar o acompanhamento de chamados de alta prioridade | SQLite na tabela `notifications`; inclui o valor informado para o gestor, quando fornecido por um chamador confiável. |
| Indexação RAG | Título, descrição, soluções, acompanhamentos, ID do chamado, entidade e data de modificação | Recuperar referências de chamados solucionados/fechados | Coleção persistente Chroma e arquivo local de watermark. O processo lê uma réplica GLPI com credencial somente leitura e indexa texto livre. |
>>>>>>> port/resolveai-governance

Descrições, soluções, acompanhamentos, justificativas e evidências são campos de
texto livre: podem conter nomes, contatos, credenciais, dados de clientes,
informações de saúde ou outros dados pessoais/sensíveis não previstos no
esquema. O ResolveAI não deve assumir que esses campos contêm apenas informação
técnica.

<<<<<<< HEAD
## 3. Fluxos e limites de confiança
=======
## 4. Fluxos e limites de confiança
>>>>>>> port/resolveai-governance

1. **CSV:** o usuário carrega o arquivo no Streamlit; os dados são validados e
   apresentados para pesquisa local. A aplicação não indica, por si só, a
   classificação de acesso do arquivo nem o prazo de descarte da sessão.
2. **GLPI:** o navegador chama um endpoint PHP do plugin. O endpoint verifica a
   sessão e o acesso de leitura ao chamado antes de encaminhar título e
<<<<<<< HEAD
   descrição ao `RESOLVEAI_API_URL`. A URL é configurada no ambiente do PHP e o
   token é opcional. O backend expõe endpoints de análise, auditoria e
   notificações.
3. **RAG:** um processo separado lê uma réplica GLPI, seleciona chamados
   solucionados/fechados com solução, transforma texto e grava documentos no
   Chroma. Existe filtro por entidade na função de busca; a aplicação desse
   filtro deve sempre usar a entidade obtida de contexto autorizado, nunca uma
   escolha livre do cliente.
=======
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
>>>>>>> port/resolveai-governance

O provedor, a região de processamento, os operadores/suboperadores, os
contratos aplicáveis e os fluxos de rede implantados precisam ser confirmados
no ambiente real. Não foi possível inferi-los apenas pelo repositório.

<<<<<<< HEAD
## 4. Controles mínimos propostos

### Acesso e segregação

- Manter o controle de acesso ao chamado no GLPI e aplicar autorização também
  aos endpoints do backend. Antes de disponibilizar `/audit`,
  `/notifications` ou ações relacionadas, exigir autenticação e autorização
  por função; não confiar apenas no fato de o endpoint não estar na interface.
=======
## 5. Controles mínimos propostos

### Acesso e segregação

- Manter o controle de acesso ao chamado no GLPI. Proteger `/audit`,
  `/notifications`, `/recurrences/decisions` e `/notifications/*/mark-sent` com
  `RESOLVEAI_ADMIN_TOKEN`; os endpoints administrativos ficam desativados se
  esse token não estiver configurado. Configurar e guardar esse token como
  segredo.
- Definir `RESOLVEAI_API_TOKEN` em ambos os lados (GLPI e backend) para exigir
  autenticação em `/analyze` e `/feedback`; sem token, o backend aceita essas
  chamadas sem bearer token.
>>>>>>> port/resolveai-governance
- Restringir consultas e resultados RAG às entidades e permissões efetivas do
  usuário; testar explicitamente cenários multi-entidade.
- Separar permissões de operador, gestor, administrador e auditor. Conceder
  contas de serviço somente leitura no GLPI quando a função exigir leitura.
- Restringir rede, volumes, arquivos SQLite/Chroma, backups e credenciais a
  operadores autorizados. Usar TLS entre componentes fora de uma rede local
  confiável.

### Minimização e uso de IA

- Enviar somente os campos necessários à finalidade autorizada.
- Antes de indexar ou enviar texto livre a um serviço externo, remover ou
  mascarar identificadores e segredos que não sejam necessários. A regra deve
  ser testada com dados representativos e ter tratamento definido para casos
  em que a remoção não seja confiável.
- Não usar dados de chamados para treinamento de modelos ou finalidade
<<<<<<< HEAD
  secundária sem aprovação, transparência e base legal documentadas.
- Se um provedor externo vier a ser integrado, aprovar previamente região,
=======
  secundária sem aprovação, transparência e base legal documentadas. A opção
  Claude exige validação específica do tratamento pela Anthropic.
- Antes de habilitar um provedor externo, aprovar previamente região,
>>>>>>> port/resolveai-governance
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

<<<<<<< HEAD
## 5. Lacunas observadas no repositório

- A API FastAPI não mostra autenticação/autorização nas rotas de auditoria e
  notificações; `RESOLVEAI_API_TOKEN` aparece como opcional no plugin GLPI.
- `audit_events.payload` persiste o payload integral da decisão, incluindo
  evidência e outros campos livres recebidos.
- Não há política nem mecanismo de retenção/descarte para SQLite, notificações,
  auditoria ou índice Chroma.
- O pipeline RAG indexa texto de chamados, soluções e acompanhamentos sem
  anonimização visível. O filtro por entidade existe na função de busca, mas
  precisa ser aplicado pela camada que autentica e autoriza cada consulta.
- Não há, no código examinado, fluxo para atender pedidos de acesso, correção
  ou eliminação de dados de ponta a ponta.
- A autenticação, os perfis de auditoria e a segregação de funções não estão
  descritos como controles implementados no backend.
=======
## 6. Lacunas observadas no repositório

- `/audit`, `/notifications` e as ações de recorrência exigem o token
  administrativo; a autenticação de `/analyze` e `/feedback` continua opcional
  se `RESOLVEAI_API_TOKEN` não for configurado.
- A aplicação registra a decisão e a justificativa em SQLite. A evidência é
  armazenada na decisão de recorrência; o payload separado de auditoria contém
  somente classificação e chave de recorrência.
- Não há política nem mecanismo de retenção/descarte para SQLite, notificações,
  auditoria ou índice Chroma.
- O pipeline RAG em `backend/app/index.py` indexa texto de chamados, soluções e
  acompanhamentos sem anonimização visível. A consulta é filtrada pela entidade
  enviada pelo plugin; confirmar a origem autorizada e testar isolamento entre
  entidades.
- Não há, no código examinado, fluxo para atender pedidos de acesso, correção
  ou eliminação de dados de ponta a ponta.
- O token administrativo é compartilhado e não comprova o papel de gestor de
  cada pessoa. O backend ainda não vincula `actor` à identidade autenticada do
  GLPI nem aplica segregação de funções por usuário.
- A decisão de recorrência exige o token administrativo compartilhado, mas o
  campo `actor` vem no corpo da requisição; o backend não comprova a identidade
  individual nem o papel de gestor informado. Não usar essa rota para decisões
  reais de gestores até integrar identidade e autorização do GLPI.
>>>>>>> port/resolveai-governance
- Não há evidência no repositório sobre localização dos dados, gestão de
  backups, monitoramento de acesso a volumes, avaliação de fornecedor ou
  processo de resposta a incidentes.

As lacunas acima são observações do código e da documentação disponíveis; a
implantação pode ter controles externos que ainda precisam ser inventariados.

<<<<<<< HEAD
## 6. Papéis de governança propostos
=======
## 7. Papéis de governança propostos
>>>>>>> port/resolveai-governance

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

<<<<<<< HEAD
## 7. Decisões necessárias antes de produção
=======
## 8. Decisões necessárias antes de produção
>>>>>>> port/resolveai-governance

| Decisão | Responsável sugerido | Estado |
|---|---|---|
| Identificar controlador, encarregado e dono de cada conjunto de dados | Privacidade/Jurídico e negócio | Pendente |
| Confirmar finalidades, base legal e aviso de privacidade aplicável | Controlador e Privacidade/Jurídico | Pendente |
<<<<<<< HEAD
=======
| Avaliar a necessidade de RIPD e documentar o acompanhamento do PL nº 2.338/2023 | Controlador, encarregado e Jurídico | Pendente |
>>>>>>> port/resolveai-governance
| Definir prazos de retenção por classe de dado, inclusive auditoria e RAG | Controlador, Jurídico e Segurança | Pendente |
| Definir campos proibidos e regra de mascaramento para texto livre | Segurança, Privacidade e suporte | Pendente |
| Confirmar perfis, autorização por endpoint e isolamento multi-entidade | Dono do produto e Segurança | Pendente |
| Confirmar ambiente, localização, backups, operadores e fornecedores externos | Operações e Privacidade/Jurídico | Pendente |
| Aprovar procedimento de direitos dos titulares e de incidentes | Encarregado e Segurança | Pendente |
| Testar descarte, exclusão no índice RAG e restauração de backup | Operações e auditoria | Pendente |

<<<<<<< HEAD
## 8. Critérios de liberação
=======
## 9. Critérios de liberação
>>>>>>> port/resolveai-governance

Não liberar para produção com dados reais até que os itens pendentes acima
tenham responsáveis e decisões registradas; os endpoints estejam protegidos;
as regras de acesso por chamado/entidade tenham testes; os prazos de retenção e
descarte estejam implementados e verificados; e os processos de transparência,
solicitações e incidentes estejam aprovados pela organização.

<<<<<<< HEAD
## 9. Referências internas

- Integração e requisitos GLPI: [`glpi/plugins/resolveai/README.md`](glpi/plugins/resolveai/README.md)
- Rotas da API: [`backend/app/main.py`](backend/app/main.py)
- Persistência xação e filtro por entidade do RAG: [`src/glpi_rag.py`](src/glpi_rag.py)
- Importação local de CSV: [`src/importacao.py`](src/importacao.py) e
  [`app.py`](app.py)
de auditoria, decisões e notificações:
  [`backend/app/ticket_manager.py`](backend/app/ticket_manager.py)
- Extração, inde
=======
## 10. Referências internas

- Integração e requisitos GLPI: [`glpi/plugins/resolveai/README.md`](glpi/plugins/resolveai/README.md)
- Rotas da API: [`backend/app/main.py`](backend/app/main.py)
- Persistência de auditoria, decisões e notificações:
  [`backend/app/ticket_manager.py`](backend/app/ticket_manager.py)
- Indexação GLPI e RAG: [`backend/app/index.py`](backend/app/index.py),
  [`backend/app/connectors/glpi.py`](backend/app/connectors/glpi.py) e
  [`backend/app/knowledge/chroma.py`](backend/app/knowledge/chroma.py)
- Importação local de CSV: [`src/importacao.py`](src/importacao.py) e
  [`app.py`](app.py)
>>>>>>> port/resolveai-governance
