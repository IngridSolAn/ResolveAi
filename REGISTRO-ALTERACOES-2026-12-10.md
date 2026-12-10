# Registro de alterações — 10/12/2026

## Objetivo

Registrar as proteções adicionadas ao backend do ResolveAI para reduzir a
exposição de dados pessoais, mitigar prompt injection e permitir a suspensão
emergencial das análises por IA.

## O que foi implementado

### Proteção dos dados e das entradas

- Criado `backend/app/security.py` para concentrar a limpeza de texto,
  mascaramento de dados reconhecidos, detecção de padrões conhecidos de prompt
  injection e validação da saída da IA.
- Na indexação do GLPI, o conector remove conteúdo HTML oculto, comentários e
  caracteres Unicode invisíveis antes de preparar os documentos para o Chroma.
- Dados pessoais reconhecidos por padrões, como CPF, CNPJ, e-mail, telefone e
  IPv4 privado, são mascarados nos fluxos de indexação, recuperação e análise.
- A análise é bloqueada antes de chamar o modelo quando padrões conhecidos de
  prompt injection aparecem no chamado. Casos recuperados do RAG também são
  verificados.
- O prompt delimita chamado e histórico RAG em tags XML e trata esse conteúdo
  como dado não confiável; o texto é escapado antes de ser incorporado.
- Permanecem os limites da API para título (1.000 caracteres) e descrição
  (50.000 caracteres).

### Validação da saída

- A saída passa por schema estrito compatível com o contrato já consumido pelo
  plugin GLPI.
- O guardrail bloqueia padrões conhecidos de vazamento de instruções internas,
  nomes de variáveis secretas e consultas SQL; mascara dados reconhecidos e
  remove links externos e imagens.
- A resposta mantém os campos esperados pelo GLPI, sem adotar o schema
  alternativo sugerido durante a discussão.
- Erros de análise são registrados sem incluir o texto integral do chamado.

### Kill Switch

- Criado `backend/app/killswitch.py`.
- O bloqueio pode ser ativado pela variável `RESOLVEAI_KILLSWITCH` (`1`,
  `true`, `yes` ou `on`) ou pela presença do arquivo
  `data/KILLSWITCH_ACTIVE`.
- O endpoint `/analyze` verifica o estado antes de executar a análise. Com o
  bloqueio ativo, responde HTTP 503 e não chama a IA.
- Foram adicionadas rotas administrativas, protegidas por
  `RESOLVEAI_ADMIN_TOKEN`:
  - `GET /admin/killswitch`: consulta o estado e sua origem;
  - `POST /admin/killswitch/activate`: ativa o arquivo sentinela;
  - `POST /admin/killswitch/deactivate`: remove o arquivo sentinela.
- Se a variável de ambiente estiver ativa, remover o arquivo não desliga o
  Kill Switch. A rota informa que o bloqueio permanece ativo.
- No container, o diretório de trabalho é `/app` e o volume persistente já
  montado em `/app/data` guarda o arquivo padrão entre reinícios.

## Documentação e testes

- Atualizados `README.md`, `.env.example` e
  `PROTECAO-DADOS-GOVERNANCA.md`.
- Adicionados testes para o Kill Switch, os guardrails de saída, os fluxos de
  análise e a integração com o conector GLPI.
- Última execução do conjunto do backend: **69 testes passaram, 4 foram
  ignorados**. Foi exibido um aviso de depreciação do `TestClient`/Starlette;
  não houve falhas.
- `git diff --check` não apontou problemas de whitespace.

## Limitações e pontos de atenção

- A detecção e a anonimização são heurísticas; padrões não identificam todos
  os nomes, segredos ou dados pessoais e não garantem anonimização completa.
- Documentos existentes no Chroma não são corrigidos automaticamente. Uma
  reindexação controlada é necessária para aplicar as novas regras ao conteúdo
  já persistido.
- O `docker-compose.yml` já continha marcadores de conflito antes deste
  trabalho e não foi alterado. O arquivo sentinela usa o volume existente, mas
  a variável `RESOLVEAI_KILLSWITCH` precisa ser repassada ao ambiente do
  serviço pelo mecanismo de implantação; o `.env` não é passado
  automaticamente pelo Compose sem configuração explícita.
- As alterações estão no worktree local, sem commit ou push. A branch `main`
  estava dois commits atrás de `origin/main` na verificação.

## Arquivos principais

- `backend/app/security.py`
- `backend/app/killswitch.py`
- `backend/app/main.py`
- `backend/app/core/models.py`
- `backend/app/core/service.py`
- `backend/app/connectors/glpi.py`
- `backend/app/knowledge/chroma.py`
- `backend/app/prompts.py`
- `backend/tests/test_privacy.py`
- `backend/tests/test_killswitch.py`
- `backend/tests/test_main.py`
