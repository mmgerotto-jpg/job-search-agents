#!/usr/bin/env python3
"""Generates CRITERIOS_DE_BUSCA.md (readable, for the triager and for the Notion mirror) from criterios.yaml."""
import os
import sys
from . import criterios as CR


def render(c):
    L = ["# Search criteria (generated from criterios.yaml; do not edit here)", ""]
    l = c["limiares"]
    L += [f"HIGH: score ≥ {l['alta']} with strong geography · MEDIUM: ≥ {l['media']} · automatic triage: up to {l['max_triagens_por_rodada']} per round", "", "## Tracks"]
    for k, t in c["trilhas"].items():
        L += [f"**{k} — {t['nome']}** (+{t['pontos']}): " + " · ".join(t["titulos"]), ""]
    L += ["## Knockouts (automatic discard)", ""]
    L += [f"- **{r['id']}** [{r['escopo']}]: {r['motivo']}" for r in c["eliminatorios"]]
    L += ["", "## Penalties", ""] + [f"- {r['pontos']:+d} **{r['id']}**: {r['motivo']}" for r in c["penalidades"]]
    rotulo = {"forte": "strong", "fraca": "weak (MEDIUM only)",
              "eua_remoto": "remote enters as MEDIUM with a \"visa to check\" warning; on-site blocks", "bloqueia": "blocks"}
    L += ["", "## Geography (from sistema/locais.yaml)", ""]
    for nome, r in (CR.carregar_locais().get("regioes") or {}).items():
        L.append(f"- **{r.get('nome', nome)}** [{rotulo.get(r.get('radar'), r.get('radar'))}]: " + ", ".join(map(str, r.get("termos_radar", []))))
    L += ["", "## Bonuses"]
    for k, b in c["bonus"].items():
        L.append(f"- {k} (+{b['pontos']}): " + ", ".join(b["empresas"]))
    return "\n".join(L) + "\n"


def main():
    txt = render(CR.carregar())
    destino = os.path.join(CR.RAIZ, "CRITERIOS_DE_BUSCA.md")
    if "--check" in sys.argv:
        return 0 if os.path.exists(destino) and open(destino, encoding="utf-8").read() == txt else 1
    open(destino, "w", encoding="utf-8").write(txt)
    print("ok:", destino)
    return 0


if __name__ == "__main__":
    sys.exit(main())
