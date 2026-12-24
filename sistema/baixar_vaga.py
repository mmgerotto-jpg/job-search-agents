#!/usr/bin/env python3
"""
baixar_vaga.py: downloads the full text of a job posting through the ATS public APIs, without a browser.

Pages built by JavaScript (Ashby, Eightfold, Gupy, the new Greenhouse) forced the triager to open Chrome
and left tabs open. This script tries the platform's public API first and returns the text plus the
application-form questions.

Usage:
    python3 sistema/baixar_vaga.py <job URL> [--saida "<role folder>/_partes/vaga.txt"]

Platforms: Greenhouse (EU included), Ashby, Lever, Eightfold, Gupy.
Output: title, location, link and description as text; form questions when the API exposes them
(Greenhouse and Ashby). Exit code 0 = downloaded; 2 = platform not recognised or the API failed
(then, and only then, use the browser).

Reads public pages only. Sends nothing, logs into nothing.
"""
import html
import json
import re
import sys
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"}


def _get(url, data=None, headers=None):
    h = dict(UA)
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", errors="replace")


def _texto(html_str):
    t = html.unescape(html_str or "")
    t = re.sub(r"<br\s*/?>|</p>|</li>|</h\d>|</div>", "\n", t, flags=re.I)
    t = re.sub(r"<li[^>]*>", "- ", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def greenhouse(u):
    m = re.search(r"greenhouse\.io/(?:embed/job_app\?for=)?([^/?#]+)/jobs/(\d+)", u) or \
        re.search(r"[?&]gh_jid=(\d+)", u)
    if not m:
        return None
    if m.re.pattern.startswith(r"[?&]gh_jid"):
        return None  # unknown board: needs the greenhouse URL
    board, jid = m.group(1), m.group(2)
    bases = ["https://boards-api.greenhouse.io"]
    if "eu.greenhouse.io" in u:
        bases.insert(0, "https://boards-api.eu.greenhouse.io")
    for base in bases:
        try:
            d = json.loads(_get(f"{base}/v1/boards/{board}/jobs/{jid}?questions=true"))
            perguntas = [f"{'*' if q.get('required') else ' '} {q.get('label','')}" for q in d.get("questions", [])]
            return {"titulo": d.get("title"), "local": (d.get("location") or {}).get("name"),
                    "link": d.get("absolute_url") or u, "texto": _texto(d.get("content")), "perguntas": perguntas}
        except Exception:
            continue
    return None


def ashby(u):
    m = re.search(r"jobs\.ashbyhq\.com/([^/?#]+)/([0-9a-f-]{36})", u) or re.search(r"ashby_jid=([0-9a-f-]{36})", u)
    if not m or m.lastindex < 2:
        return None
    org, jid = m.group(1), m.group(2)
    d = json.loads(_get(f"https://api.ashbyhq.com/posting-api/job-board/{org}?includeCompensation=true"))
    job = next((j for j in d.get("jobs", []) if j.get("id") == jid), None)
    if not job:
        return None
    sec = ", ".join(s.get("location", "") for s in job.get("secondaryLocations", []) or [])
    local = f"{job.get('location')}" + (f" (secondary: {sec})" if sec else "") + f" | {job.get('workplaceType') or ''}"
    perguntas = []
    try:
        q = {"operationName": "ApiJobPosting", "variables": {"organizationHostedJobsPageName": org, "jobPostingId": jid},
             "query": "query ApiJobPosting($organizationHostedJobsPageName: String!, $jobPostingId: String!) { jobPosting(organizationHostedJobsPageName: $organizationHostedJobsPageName, jobPostingId: $jobPostingId) { applicationForm { sections { fieldEntries { ... on FormFieldEntry { isRequired field } } } } } }"}
        g = json.loads(_get("https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiJobPosting", json.dumps(q).encode(),
                            {"content-type": "application/json"}))
        for s in g["data"]["jobPosting"]["applicationForm"]["sections"]:
            for f in s["fieldEntries"]:
                perguntas.append(f"{'*' if f.get('isRequired') else ' '} {f['field'].get('title','')}")
    except Exception:
        pass
    comp = (job.get("compensation") or {}).get("compensationTierSummary")
    return {"titulo": job.get("title"), "local": local, "link": job.get("jobUrl") or u,
            "texto": (f"Compensation: {comp}\n\n" if comp else "") + (job.get("descriptionPlain") or _texto(job.get("descriptionHtml"))),
            "perguntas": perguntas}


def lever(u):
    m = re.search(r"jobs\.(?:eu\.)?lever\.co/([^/?#]+)/([0-9a-f-]{36})", u)
    if not m:
        return None
    base = "https://api.eu.lever.co" if ".eu." in u else "https://api.lever.co"
    d = json.loads(_get(f"{base}/v0/postings/{m.group(1)}/{m.group(2)}?mode=json"))
    listas = "\n\n".join(f"{l.get('text','')}\n{_texto(l.get('content'))}" for l in d.get("lists", []))
    return {"titulo": d.get("text"), "local": (d.get("categories") or {}).get("location"), "link": d.get("hostedUrl") or u,
            "texto": d.get("descriptionPlain", "") + "\n\n" + listas + "\n\n" + (d.get("additionalPlain") or ""), "perguntas": []}


def eightfold(u):
    m = re.search(r"https?://([^/]+\.eightfold\.ai)/careers/job/(\d+)", u)
    if not m:
        return None
    host, jid = m.group(1), m.group(2)
    dominios = [None] + [f"{host.split('.')[0]}.com"]
    for dom in dominios:
        try:
            url = f"https://{host}/api/apply/v2/jobs/{jid}" + (f"?domain={dom}" if dom else "")
            d = json.loads(_get(url))
            if d.get("job_description"):
                return {"titulo": d.get("name"), "local": ", ".join(d.get("locations") or []) or d.get("location"),
                        "link": u, "texto": _texto(d.get("job_description")), "perguntas": []}
        except Exception:
            continue
    return None


def gupy(u):
    if ".gupy.io/jobs/" not in u:
        return None
    pagina = _get(u)
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', pagina, re.S)
    if not m:
        return None
    job = json.loads(m.group(1))["props"]["pageProps"]["job"]
    partes = [("Description", job.get("description")), ("Responsibilities", job.get("responsibilities")),
              ("Requirements", job.get("prerequisites")), ("Nice to have", job.get("relevantExperiences"))]
    texto = "\n\n".join(f"## {n}\n{_texto(v)}" for n, v in partes if v)
    return {"titulo": job.get("name"), "local": job.get("workplaceType"), "link": u, "texto": texto, "perguntas": []}


def baixar(u):
    for f in (greenhouse, ashby, lever, eightfold, gupy):
        try:
            r = f(u)
        except Exception:
            r = None
        if r and r.get("texto"):
            r["plataforma"] = f.__name__
            return r
    return None


def main():
    for _s in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    u = sys.argv[1]
    if "revolutpeople.com" in u:
        print("Revolut People: the page sits behind an anti-bot check and has no known public API. "
              "Do not try to work around it: open the posting in your own browser.")
        sys.exit(2)
    saida = sys.argv[sys.argv.index("--saida") + 1] if "--saida" in sys.argv else None
    r = baixar(u)
    if not r:
        print("COULD NOT download through the API (platform not recognised or API closed). Use the browser for this posting only.")
        sys.exit(2)
    out = (f"{r['titulo']}\nLocation: {r['local']}\n{r['link']}\n(API {r['plataforma']})\n\n{r['texto'].strip()}\n")
    if r["perguntas"]:
        out += "\n## Application form questions (* required)\n" + "\n".join(f"- {p}" for p in r["perguntas"]) + "\n"
    if saida:
        with open(saida, "w", encoding="utf-8") as fh:
            fh.write(out)
        print(f"saved: {saida} ({len(out.split())} words, {r['plataforma']})")
    else:
        print(out)


if __name__ == "__main__":
    main()
