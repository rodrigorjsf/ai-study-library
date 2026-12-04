#!/usr/bin/env python3
"""Render a validated plan.json into a phone-sized HTML page and PDF.

Usage: render_pdf.py RUN_DIR [--html-only]

RUN_DIR holds profile.json, plan.json and verdict.json. The renderer refuses unless
check_plan.py passes and verdict.json says PASS for the exact bytes of plan.json
(its `plan_sha256`). Writes RUN_DIR/plan.html and RUN_DIR/plan.pdf.
Stdlib only; the PDF is printed by a local Chromium (headless shell, Chromium or Chrome).
"""
import glob
import hashlib
import html
import json
import os
import shutil
import subprocess
import sys
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import check_plan  # noqa: E402

LABELS = {
    "pt-BR": {
        "weeks": "semanas", "start": "início", "sessions_wk": "treinos/sem", "goal": "Objetivo",
        "how": "Como usar este plano", "scale": "Escala de intensidade", "schedule": "Sua semana-tipo",
        "phases": "Fases do ciclo", "week": "Semana", "weeks_cap": "Semanas", "deload": "DESCARGA",
        "warmup": "Aquecimento", "cooldown": "Volta à calma", "rest": "descanso", "tempo": "cadência",
        "rounds": "voltas", "tests": "Testes e métricas", "when": "Semanas", "subs": "Substituições",
        "if": "Se", "flags": "Pare e procure um profissional se", "refs": "Base científica",
        "min": "min", "footer": "Plano gerado por um agente e validado contra a sua ficha e a evidência citada. Não substitui avaliação médica ou de fisioterapeuta.",
        "fmt": {"straight": "séries normais", "superset": "exercícios alternados", "circuit": "circuito",
                "emom": "a cada minuto (EMOM)", "amrap": "máximo de voltas no tempo (AMRAP)", "intervals": "intervalado"},
        "glossary": "Como ler este plano", "gl_how": "Como fazer", "gl_example": "Exemplo",
        "mod": {"gym": "academia", "calisthenics": "calistenia", "circuit": "circuito", "mixed": "misto"},
        "eyebrow": "Plano de treino",
    },
    "en": {
        "weeks": "weeks", "start": "start", "sessions_wk": "sessions/wk", "goal": "Goal",
        "how": "How to use this plan", "scale": "Intensity scale", "schedule": "Your typical week",
        "phases": "Cycle phases", "week": "Week", "weeks_cap": "Weeks", "deload": "DELOAD",
        "warmup": "Warm-up", "cooldown": "Cool-down", "rest": "rest", "tempo": "tempo",
        "rounds": "rounds", "tests": "Tests and metrics", "when": "Weeks", "subs": "Substitutions",
        "if": "If", "flags": "Stop and see a professional if", "refs": "Evidence base",
        "min": "min", "footer": "Plan written by an agent and validated against your profile and the cited evidence. It does not replace a medical or physiotherapy assessment.",
        "fmt": {"straight": "straight sets", "superset": "alternating exercises", "circuit": "circuit",
                "emom": "every minute (EMOM)", "amrap": "most rounds in the time (AMRAP)", "intervals": "intervals"},
        "glossary": "How to read this plan", "gl_how": "How to do it", "gl_example": "Example",
        "mod": {"gym": "gym", "calisthenics": "calisthenics", "circuit": "circuit", "mixed": "mixed"},
        "eyebrow": "Training plan",
    },
}
PHASE_COLORS = ["#13617e", "#1fa2b8", "#0b2545", "#e8a33d", "#7a6fb0", "#c8553d"]
WAVES = ('<svg class="waves" viewBox="0 0 400 100" preserveAspectRatio="none">'
         '<path d="M0 40 Q50 10 100 40 T200 40 T300 40 T400 40 V100 H0Z" fill="#fff"/>'
         '<path d="M0 65 Q50 35 100 65 T200 65 T300 65 T400 65 V100 H0Z" fill="#fff" opacity=".6"/></svg>')


def e(value):
    return html.escape("" if value is None else str(value))


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def find_browser():
    env = os.environ.get("COACH_CHROME")
    if env and os.path.exists(env):
        return env
    cache = os.path.expanduser("~/.cache/ms-playwright")
    for pattern in ("chromium_headless_shell-*/*/chrome-headless-shell", "chromium-*/chrome-linux*/chrome"):
        hits = sorted(glob.glob(os.path.join(cache, pattern)))
        if hits:
            return hits[-1]
    for name in ("chrome-headless-shell", "chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        found = shutil.which(name)
        if found:
            return found
    sys.exit("No Chromium found. Install one with `npx playwright install chromium-headless-shell` "
             "or set COACH_CHROME to a Chrome/Chromium binary.")


def fmt_date(iso, lang):
    y, m, d = (int(x) for x in iso.split("-"))
    return date(y, m, d).strftime("%d/%m/%Y" if lang.startswith("pt") else "%Y-%m-%d")


def week_dates(start_iso, first, last, lang):
    y, m, d = (int(x) for x in start_iso.split("-"))
    a = date(y, m, d) + timedelta(weeks=first - 1)
    b = date(y, m, d) + timedelta(weeks=last, days=-1)
    f = "%d/%m" if lang.startswith("pt") else "%b %d"
    return f"{a.strftime(f)} – {b.strftime(f)}"


def build_html(plan, css):
    lang = plan.get("language", "pt-BR")
    L = LABELS.get(lang) or LABELS["pt-BR" if lang.startswith("pt") else "en"]
    phases = plan.get("phases") or []
    pcolor = {p["id"]: PHASE_COLORS[i % len(PHASE_COLORS)] for i, p in enumerate(phases)}
    pname = {p["id"]: p.get("name", p["id"]) for p in phases}
    sessions = plan.get("sessions") or {}
    micro = plan.get("microcycles") or []
    per_week = max((len(m.get("sessions") or []) for m in micro), default=0)
    out = []
    w = out.append

    w(f'<section class="cover">{WAVES}<div class="eyebrow">{e(L["eyebrow"])}</div>'
      f'<h1>{e(plan.get("title"))}</h1><div class="summary">{e(plan.get("athlete_summary"))}</div>'
      f'<div class="goal"><b>{e(L["goal"])}</b>{e(plan.get("goal"))}</div><div class="facts">'
      f'<div class="fact"><span class="n">{e(plan.get("weeks_total"))}</span><span class="l">{e(L["weeks"])}</span></div>'
      f'<div class="fact"><span class="n">{per_week}</span><span class="l">{e(L["sessions_wk"])}</span></div>'
      f'<div class="fact"><span class="n" style="font-size:10pt;white-space:nowrap">{e(fmt_date(plan["start_date"], lang))}</span>'
      f'<span class="l">{e(L["start"])}</span></div></div></section>')

    if plan.get("glossary"):
        # COM-1: every term the plan uses is explained before the first page that uses it.
        w(f'<section><h2>{e(L["glossary"])}</h2>')
        for g in plan["glossary"]:
            name = f' <span class="gl-name">({e(g.get("name"))})</span>' if g.get("name") else ""
            example = (f'<div class="gl-line"><b>{e(L["gl_example"])}:</b> {e(g["example"])}</div>'
                       if g.get("example") else "")
            w(f'<div class="card gl"><div class="gl-term">{e(g.get("term"))}{name}</div>'
              f'<div class="gl-line">{e(g.get("meaning"))}</div>'
              f'<div class="gl-line"><b>{e(L["gl_how"])}:</b> {e(g.get("how"))}</div>{example}</div>')
        w("</section>")

    # One card per instruction: a single long card breaks across pages and strands its padding on a blank page.
    w(f'<section class="newpage"><h2>{e(L["how"])}</h2>')
    for item in plan.get("how_to_use") or []:
        w(f'<div class="card how">{e(item)}</div>')
    if plan.get("intensity_scale"):
        w(f'<div class="card"><b>{e(L["scale"])}</b>')
        for row in plan["intensity_scale"]:
            w(f'<div class="scale-row"><span class="k">{e(row.get("label"))}</span><span>{e(row.get("meaning"))}</span></div>')
        w("</div>")
    w("</section>")

    w(f'<section class="newpage"><h2>{e(L["schedule"])}</h2>')
    for day in plan.get("schedule") or []:
        w(f'<div class="day"><div class="dname">{e(day.get("day"))}</div><div class="slots">')
        for slot in day.get("slots") or []:
            t = f'<span class="t">{e(slot.get("time"))}</span>' if slot.get("time") else ""
            w(f'<span class="pill {e(slot.get("kind"))}">{t}{e(slot.get("label"))}</span>')
        w("</div></div>")
    w("</section>")

    total = plan.get("weeks_total") or 1
    w(f'<section><h2>{e(L["phases"])}</h2><div class="timeline">')
    for p in phases:
        a, b = p["weeks"]
        w(f'<div style="flex:{b - a + 1};background:{pcolor[p["id"]]}">{e(p.get("name"))}</div>')
    w("</div>")
    for p in phases:
        a, b = p["weeks"]
        w(f'<div class="card phase-card" style="border-color:{pcolor[p["id"]]}"><span class="wk">{e(L["weeks_cap"])} {a}–{b}</span>'
          f'<div class="ph">{e(p.get("name"))}</div><div class="small">{e(p.get("focus"))}</div></div>')
    w("</section>")

    for m in micro:
        a, b = m["weeks"]
        label = f'{L["week"]} {a}' if a == b else f'{L["weeks_cap"]} {a}–{b}'
        badge = f' <span class="badge">{e(L["deload"])}</span>' if m.get("deload") else ""
        w(f'<div class="micro-head" style="background:{pcolor.get(m.get("phase"), "#0b2545")}">'
          f'<div class="w">{e(week_dates(plan["start_date"], a, b, lang))}</div>'
          f'<h3 class="p">{e(label)} · {e(pname.get(m.get("phase"), ""))}{badge}</h3><div class="f">{e(m.get("focus"))}</div></div>')
        for ms in m.get("sessions") or []:
            s = sessions.get(ms.get("session"), {})
            mod = L["mod"].get(s.get("modality"), s.get("modality"))
            # A .keep wrapper chains the session head, the warm-up and the first block's title to the first
            # exercise's head (break-after: avoid), so a page break never strands a heading at a page bottom.
            w(f'<div class="session"><div class="keep"><div class="session-head"><div class="d">{e(ms.get("day"))}</div>'
              f'<div class="n">{e(s.get("name"))}</div><div class="m">{e(mod)} · ~{e(s.get("duration_min"))} {e(L["min"])}</div></div>')
            if s.get("warmup"):
                w(f'<div class="warm"><b>{e(L["warmup"])}:</b> {e(" · ".join(s["warmup"]))}</div>')
            def ex_html(ex):
                chips = [f'<span class="chip vol">{e(ex.get("sets"))} × {e(ex.get("reps"))}</span>',
                         f'<span class="chip int">{e(ex.get("intensity"))}</span>']
                if ex.get("rest_s"):
                    chips.append(f'<span class="chip">{e(L["rest"])} {e(ex["rest_s"])} s</span>')
                if ex.get("tempo"):
                    chips.append(f'<span class="chip">{e(L["tempo"])} {e(ex["tempo"])}</span>')
                note = f'<div class="note">{e(ex["notes"])}</div>' if ex.get("notes") else ""
                # Name and chips stay together (.ex-head); a long note may continue on the next page.
                return (f'<div class="ex"><div class="ex-head"><div class="en">{e(ex.get("name"))}</div>'
                        f'<div class="chips">{"".join(chips)}</div></div>{note}</div>')

            keep_open = True  # the .keep opened with the session head
            for block in ms.get("blocks") or []:
                fmt = L["fmt"].get(block.get("format"), block.get("format"))
                rounds = f' · {block["rounds"]} {L["rounds"]}' if block.get("rounds") else ""
                exercises = block.get("exercises") or []
                if not keep_open:
                    w('<div class="keep">')
                # Block title and first exercise stay inside .keep; the rest of the block follows
                # in a continuation .block, so the nesting stays valid.
                w(f'<div class="block"><div class="block-title">{e(block.get("name"))} '
                  f'<span class="fmt">· {e(fmt)}{e(rounds)}</span></div>')
                if exercises:
                    w(ex_html(exercises[0]))
                w("</div></div>")
                keep_open = False
                if len(exercises) > 1:
                    w('<div class="block cont">' + "".join(ex_html(ex) for ex in exercises[1:]) + "</div>")
            if keep_open:
                w("</div>")
            if s.get("cooldown"):
                w(f'<div class="warm" style="padding-bottom:2.5mm"><b>{e(L["cooldown"])}:</b> {e(" · ".join(s["cooldown"]))}</div>')
            w("</div>")

    w(f'<section class="newpage"><h2>{e(L["tests"])}</h2>')
    for t in plan.get("tests") or []:
        weeks = ", ".join(str(x) for x in t.get("weeks") or [])
        w(f'<div class="card"><b>{e(t.get("name"))}</b> <span class="muted small">· {e(L["when"])} {e(weeks)}</span>'
          f'<div class="small">{e(t.get("protocol"))}</div><div class="small muted">{e(t.get("metric"))}</div></div>')
    w("</section>")

    if plan.get("substitutions"):
        w(f'<section><h2>{e(L["subs"])}</h2>')
        for sub in plan["substitutions"]:
            w(f'<div class="card sub"><div class="if">{e(L["if"])}: {e(sub.get("if"))}</div>'
              f'<div class="swap">{e(sub.get("replace"))} → {e(sub.get("with"))}</div><div class="why">{e(sub.get("why"))}</div></div>')
        w("</section>")

    w(f'<section><h2>{e(L["flags"])}</h2><div class="card flag"><ul class="clean">')
    for f in plan.get("red_flags") or []:
        w(f"<li>{e(f)}</li>")
    w("</ul></div></section>")

    w(f'<section><h2>{e(L["refs"])}</h2><ol class="refs">')
    for r in plan.get("references") or []:
        w(f"<li>{e(r)}</li>")
    w(f'</ol><div class="footer-note">{e(L["footer"])}</div></section>')

    return (f'<!doctype html><html lang="{e(lang)}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{e(plan.get("title"))}</title><style>{css}</style></head><body>{"".join(out)}</body></html>')


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    run = os.path.abspath(argv[1])
    html_only = "--html-only" in argv
    plan_path = os.path.join(run, "plan.json")
    with open(plan_path, encoding="utf-8") as fh:
        plan = json.load(fh)
    with open(os.path.join(run, "profile.json"), encoding="utf-8") as fh:
        profile = json.load(fh)
    with open(os.path.join(SKILL, "references", "programming-rules.md"), encoding="utf-8") as fh:
        rules = check_plan.rule_ids_in(fh.read())
    with open(os.path.join(SKILL, "references", "evidence.md"), encoding="utf-8") as fh:
        sources = check_plan.source_ids_in(fh.read())
    report = check_plan.check(plan, profile, rules, sources)
    if not report["ok"]:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        sys.exit("REFUSED: check_plan.py found errors.")

    if not html_only:
        verdict_path = os.path.join(run, "verdict.json")
        if not os.path.exists(verdict_path):
            sys.exit("REFUSED: no verdict.json; run the validator first.")
        with open(verdict_path, encoding="utf-8") as fh:
            verdict = json.load(fh)
        if verdict.get("verdict") != "PASS":
            sys.exit(f"REFUSED: validator verdict is {verdict.get('verdict')!r}, not PASS.")
        if verdict.get("plan_sha256") != sha256(plan_path):
            sys.exit("REFUSED: verdict.json was issued for a different plan.json (sha256 mismatch).")

    with open(os.path.join(SKILL, "assets", "plan.css"), encoding="utf-8") as fh:
        css = fh.read()
    html_path = os.path.join(run, "plan.html")
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(build_html(plan, css))
    print(f"wrote {html_path}")
    if html_only:
        return 0

    pdf_path = os.path.join(run, "plan.pdf")
    browser = find_browser()
    cmd = [browser, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer", "--generate-pdf-document-outline",
           f"--print-to-pdf={pdf_path}", "file://" + html_path]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not os.path.exists(pdf_path) or os.path.getsize(pdf_path) == 0:
        sys.exit(f"PDF print failed ({proc.returncode}): {proc.stderr[-800:]}")
    print(f"wrote {pdf_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
