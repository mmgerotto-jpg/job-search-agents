"""Loads and validates criterios.yaml. Fails loudly: an invalid regex or a missing key brings the round down before spending anything."""
import os
import re
import yaml

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ESCOPOS = {"titulo", "descricao", "local", "empresa", "tipo", "tudo"}


class CriteriosInvalidos(Exception):
    pass


def _rx(padrao, onde):
    try:
        return re.compile(padrao)
    except re.error as e:
        raise CriteriosInvalidos(f"invalid regex in {onde}: {padrao!r} ({e})")


def _regra(r, onde):
    for k in ("id", "padrao"):
        if k not in r:
            raise CriteriosInvalidos(f"{onde}: missing '{k}'")
    onde = f"{onde}/{r['id']}"
    if r.get("escopo", "tudo") not in ESCOPOS:
        raise CriteriosInvalidos(f"{onde}: invalid scope {r.get('escopo')!r} (use {sorted(ESCOPOS)})")
    r = dict(r)
    r.setdefault("escopo", "tudo")
    r.setdefault("min_ocorrencias", 1)
    r.setdefault("janela", 120)
    for k in ("padrao", "excecao", "excecao_global", "so_se_local", "excecao_local", "remover"):
        if r.get(k):
            r[k + "_rx"] = _rx(r[k], f"{onde}.{k}")
    return r


def _termos_rx(termos, rx_extra=()):
    """Plain terms become an alternation with letter boundaries; termos_radar_rx entries go in as regex."""
    partes = [r"(?<![a-z])" + re.escape(t) + r"(?![a-z])" for t in termos] + list(rx_extra)
    return "|".join(partes) if partes else "(?!x)x"


def carregar_locais(caminho=None):
    """sistema/locais.yaml is the single source of geography (the radar and the agents read the same file)."""
    caminho = caminho or os.environ.get("LOCAIS_YAML") or os.path.join(RAIZ, "sistema", "locais.yaml")
    if not os.path.exists(caminho):
        caminho = os.path.join(RAIZ, "sistema", "locais.example.yaml")   # public repository: only the example
    with open(caminho, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _geografia_de_locais(g, locais):
    """Builds the radar's geography patterns from locais.yaml. A list of places in criterios.yaml is an error."""
    for k in ("aceita_forte", "aceita_fraca", "bloqueia"):
        if "padrao" in (g.get(k) or {}):
            raise CriteriosInvalidos(f"geografia.{k}.padrao: geography lives in sistema/locais.yaml, not in criterios.yaml")
    if g.get("eua_remoto") and ("eua" in g["eua_remoto"] or "local_explicito" in g["eua_remoto"]):
        raise CriteriosInvalidos("geografia.eua_remoto: 'eua' and 'local_explicito' come from sistema/locais.yaml")
    por_classe = {"forte": [], "fraca": [], "eua_remoto": [], "bloqueia": []}
    rx_extra = {k: [] for k in por_classe}
    eliminam = []
    for nome, r in (locais.get("regioes") or {}).items():
        classe = r.get("radar")
        if classe not in por_classe:
            raise CriteriosInvalidos(f"locais.yaml: regioes.{nome}.radar invalid {classe!r} (use {sorted(por_classe)})")
        por_classe[classe] += [str(t).lower() for t in r.get("termos_radar", [])]
        for x in r.get("termos_radar_rx", []):
            _rx(x, f"locais.yaml regioes.{nome}.termos_radar_rx")
            rx_extra[classe].append(x)
        eliminam += [(nome, str(t).lower()) for t in r.get("termos_radar_eliminam", [])]
    sem_pais = locais.get("radar_remoto_sem_pais_rx", [])
    explicito = _termos_rx(por_classe["forte"], rx_extra["forte"])
    for k in ("aceita_forte", "aceita_fraca", "bloqueia"):
        if g.get(k) is None:
            g[k] = {}
    g["_rx_explicito"] = _rx(explicito, "geografia.explicito")
    g["aceita_forte"]["padrao"] = explicito + ("|" + "|".join(sem_pais) if sem_pais else "")
    g["aceita_fraca"]["padrao"] = _termos_rx(por_classe["fraca"], rx_extra["fraca"])
    g["bloqueia"]["padrao"] = _termos_rx(por_classe["bloqueia"] + por_classe["eua_remoto"],
                                         rx_extra["bloqueia"] + rx_extra["eua_remoto"])
    if g.get("eua_remoto"):
        g["eua_remoto"]["eua"] = _termos_rx(por_classe["eua_remoto"], rx_extra["eua_remoto"])
        g["eua_remoto"]["local_explicito"] = explicito
    if not eliminam:
        return None
    return {"id": "so_nacionais", "escopo": "tudo",
            "motivo": "Role open to nationals only (" + ", ".join(sorted({n for n, _ in eliminam})) + ", from locais.yaml)",
            "padrao": _termos_rx([t for _, t in eliminam])}


def carregar(caminho=None, locais=None):
    caminho = caminho or os.path.join(RAIZ, "criterios.yaml")
    if not os.path.exists(caminho):
        caminho = os.path.join(RAIZ, "criterios.example.yaml")   # public repository: only the example
    with open(caminho, encoding="utf-8") as f:
        c = yaml.safe_load(f)
    for k in ("limiares", "trilhas", "geografia", "eliminatorios", "penalidades", "bonus"):
        if k not in c:
            raise CriteriosInvalidos(f"criterios.yaml: missing section '{k}'")
    for k in ("alta", "media", "max_triagens_por_rodada", "max_idade_dias"):
        if k not in c["limiares"]:
            raise CriteriosInvalidos(f"limiares: missing '{k}'")
    if c["limiares"]["alta"] <= c["limiares"]["media"]:
        raise CriteriosInvalidos("limiares: 'alta' must be greater than 'media'")
    for t, d in c["trilhas"].items():
        if not d.get("titulos"):
            raise CriteriosInvalidos(f"track {t}: no titles")
        d["_rx"] = [_rx(r"(?<![a-z])" + re.escape(x) + r"(?![a-z])", f"trilha {t}/{x}") for x in d["titulos"]]
    n = c.get("nivel_alvo", {})
    n["_rx"] = [_rx(r"\b" + re.escape(x) + r"\b", "nivel_alvo") for x in n.get("titulos", [])]
    c["nivel_alvo"] = n
    for x in c.get("sinais_descricao", {}).get("termos", []):
        _rx(x, "sinais_descricao")
    c["_sinais_rx"] = [re.compile(x) for x in c.get("sinais_descricao", {}).get("termos", [])]
    g = c["geografia"]
    regra_nacionais = _geografia_de_locais(g, locais if locais is not None else carregar_locais())
    if regra_nacionais:
        c["eliminatorios"].append(regra_nacionais)
    for k in ("aceita_forte", "aceita_fraca", "bloqueia"):
        g[k]["_rx"] = _rx(g[k]["padrao"], f"geografia.{k}")
    e = g.get("eua_remoto")
    if e:
        for k in ("eua", "remoto", "texto", "local_explicito"):
            if k not in e:
                raise CriteriosInvalidos(f"geografia.eua_remoto: missing '{k}'")
        _rx(e["eua"], "geografia.eua_remoto.eua")
        _rx(e["remoto"], "geografia.eua_remoto.remoto")
        e["_rx"] = _rx(f"(?:{e['eua']}).{{0,40}}(?:{e['remoto']})|(?:{e['remoto']}).{{0,40}}(?:{e['eua']})", "geografia.eua_remoto")
        e["_rx_texto"] = _rx(e["texto"], "geografia.eua_remoto.texto")
        e["_rx_foco"] = _rx(e.get("foco_titulos", "(?!x)x"), "geografia.eua_remoto.foco_titulos")
        e["_rx_explicito"] = _rx(e["local_explicito"], "geografia.eua_remoto.local_explicito")
    ids = set()
    c["eliminatorios"] = [_regra(r, "eliminatorios") for r in c["eliminatorios"]]
    c["penalidades"] = [_regra(r, "penalidades") for r in c["penalidades"]]
    for r in c["eliminatorios"] + c["penalidades"]:
        if r["id"] in ids:
            raise CriteriosInvalidos(f"duplicate id: {r['id']}")
        ids.add(r["id"])
    return c


def carregar_watchlist(caminho=None):
    caminho = caminho or os.path.join(RAIZ, "watchlist.yaml")
    if not os.path.exists(caminho):
        caminho = os.path.join(RAIZ, "watchlist.example.yaml")
    with open(caminho, encoding="utf-8") as f:
        w = yaml.safe_load(f) or {}
    for e in w.get("empresas", []):
        if e.get("ats") not in ("greenhouse", "ashby", "lever"):
            raise CriteriosInvalidos(f"watchlist: {e.get('nome')}: invalid ats {e.get('ats')!r}")
        if not e.get("slug"):
            raise CriteriosInvalidos(f"watchlist: {e.get('nome')}: missing slug")
    return w
