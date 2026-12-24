# How applications are tracked

One place per kind of information, so nothing has to be kept in sync by memory.

| What | Where |
|---|---|
| Status of each application | The tracker: a Notion database or `Tracker.md` (start from `Tracker.example.md`) |
| Index the agents can read offline | `applications/_indice.csv`: company, role, status, applied_on |
| Everything about one role | Its folder, `applications/<Company> - <Role>/` |
| Roles triaged and discarded | `Triagens_Descartadas.md`: date, company, role, reason, link |

The `registrador` updates the tracker, the index and the discarded list. The `triador` reads them before evaluating a role.

## The folder of a role

| File | Written by |
|---|---|
| `Triagem.md` | `triador`; your decision is recorded at the end |
| `Canal_Humano.md` | `canal-humano` |
| `Entregaveis.md` | `/construir`, from your answers |
| `_partes/build_<company>.py`, resume, ATS version, letter, `Notas.md` | `construtor` |
| `Revisao.md` | `revisor` |
| `Auditoria.md` | `sistema/auditar.py` |
| `Formulario.md` | `triador` (structure), `preenchedor` (values) |

## Statuses

To apply, Applied, Screening, Interviewing, Offer, Rejected, Withdrawn.

## The silence rule

Silence does not close an application. With no reply, the status stays **Applied**, however old it gets. It becomes Rejected only with a refusal received, and Withdrawn only when you withdraw.

To follow the open ones, group them by days since "Applied on": under 14, 14 to 30, 30 to 60, over 60. A follow-up is suggested after 14 days and only when there is a named person to write to.
