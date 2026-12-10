# ResolveAI GLPI plugin

Initial GLPI 10 plugin scaffold. Copy this directory to the GLPI installation's
`plugins/resolveai` directory, then install and activate **ResolveAI** from
**Setup > Plugins**.

The plugin adds a floating **Assistente ResolveAI** (an original robot mascot)
to every page of the technician interface (`central`; it is never shown in the
simplified `helpdesk` interface). When a technician opens a ticket
(`front/ticket.form.php?id=N`), the robot expands into a larger panel and
makes an authenticated same-origin request
to `front/insights.php`. The PHP endpoint verifies that the logged-in user can
read the ticket, reads its title and description from GLPI, and forwards them
server-to-server to the configured ResolveAI API. Ticket contents and API
credentials are never sent directly by browser JavaScript.

## API contract

Configure these environment variables for the PHP process serving GLPI:

- `RESOLVEAI_API_URL`: full HTTP(S) URL of the ResolveAI analysis endpoint.
- `RESOLVEAI_API_TOKEN`: optional bearer token for that endpoint.

The endpoint is called with `POST` and a JSON body containing `ticket_id`,
`title`, `description`, and `tenant_id` (the ticket's `entities_id`, used to
restrict RAG retrieval to the same entity).

- `RESOLVEAI_API_TIMEOUT`: optional request timeout in seconds (default 300;
  local Ollama models on CPU can take minutes). It must return this structured JSON contract:

```json
{
  "diagnostico_e_evidencias": "Texto do diagnóstico e das evidências.",
  "nivel_de_confianca": {
    "percentual": 35,
    "justificativa": "Há poucos dados para confirmar a hipótese."
  },
  "passos_sugeridos_de_teste": [
    "Compare um dispositivo afetado com outro não afetado."
  ]
}
```

The GLPI plugin validates this response and renders each block separately using
text nodes, not model-generated HTML. Configure HTTPS in production; the plugin
verifies TLS certificates and does not follow redirects.

<<<<<<< HEAD
The ResolveAI FastAPI backend exposes `/health`, `/analyze`, `/recurrences/decisions`,
`/notifications`, and `/audit`. Set `RESOLVEAI_API_URL` to the `/analyze`
endpoint in production.

The agent recommends sector, impact, urgency, priority and SLA. It never closes
the ticket or confirms recurrence automatically. Recurrence and planned
maintenance decisions require an authorized manager and are persisted in the
append-only audit tables.
=======
The ResolveAI FastAPI backend exposes `/health`, `/analyze`, `/feedback`,
`/admin/metrics`, `/admin/analyses`, `/recurrences/decisions`, `/audit`,
`/notifications`, and `/notifications/{id}/mark-sent`. The analysis also
returns an operational recommendation with sector, impact, urgency, priority,
SLA, and a recurrence warning; it remains a suggestion for human review and
never closes a ticket or confirms recurrence automatically.

The recurrence, audit, and notification-management endpoints require the
separate `RESOLVEAI_ADMIN_TOKEN`. `/analyze` and `/feedback` use
`RESOLVEAI_API_TOKEN` when configured. A manager notification is added to the
outbox only when a manager value is supplied by a trusted caller.
>>>>>>> port/resolveai-governance

## Layout

- `setup.php`: plugin metadata, GLPI version compatibility, and assets
  registration.
- `hook.php`: install and uninstall hooks; no database tables are needed yet.
- `public/js/resolveai.js` and `public/css/resolveai.css`: floating assistant
  (robot SVG, panel, loading, result, "Analisar novamente" which sends
  `refresh=1`). Static files must live in `public/`: GLPI 11+ only serves
  plugin assets from there (URL `/plugins/resolveai/js/...`).
- `front/insights.php`: authenticated proxy that checks ticket read access and
  returns the analysis plus its `analysis_id`.
- `front/feedback.php`: receives the technician's 👍/👎 (`POST {analysis_id,
  helpful}`) and forwards it to the backend `/feedback` (same host as
  `RESOLVEAI_API_URL`).
- `inc/backend.php`: shared helpers (technician check, server-to-server POST,
  admin GET with `RESOLVEAI_ADMIN_TOKEN`).
- `inc/dashboard.class.php`, `front/painel.php`, `front/admin.php`,
  `public/js/painel.js`, `public/css/painel.css`: **Painel da IA** under
  *Tools* (Ferramentas), visible only to Super-Admin (`config` UPDATE right).
  `admin.php` re-checks the right and reads the backend `/admin/*` telemetry
  server-to-server; the admin token never reaches the browser.
- The backend stores recurrence decisions, audit events, and notification
  outbox entries in a separate SQLite database at
  `RESOLVEAI_DB_PATH` (persisted under `/app/data` in Docker).

## Security notes

Use an API URL controlled by the GLPI administrator, not one supplied by the
browser. Give the API token only to the PHP process environment. Keep the
ResolveAI API protected against unauthorized callers and restrict access to
ticket data according to the GLPI instance's entity and privacy policies.
