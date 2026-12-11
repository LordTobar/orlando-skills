#!/usr/bin/env python3
"""Bookkeeping for the court skill: put an idea on trial in front of a jury of Claudes.

The skill's orchestrator (Claude) drives the trial with these commands. Every sub-agent reads a
brief this script writes and writes one output file; this script checks the files, counts the votes
and renders the verdict. All state lives in .court/<run>/ in the current directory.

    python3 court.py plan [--jury N | --quick]
    python3 court.py init --case-file PATH [--jury N | --quick] [--seed S]
    python3 court.py next
    python3 court.py prompts <fase>
    python3 court.py check <fase>
    python3 court.py tally
    python3 court.py render

Phases, in order: apertura, replica, jurado, juez.
"""
import argparse
import json
import os
import random
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = ".court"
ULTIMO = os.path.join(ROOT, "ULTIMO")
PHASES = ["apertura", "replica", "jurado", "juez"]
DEFAULT_JURY = 12
QUICK_JURY = 6
WAVE = 6
CREDIT = ("_Hecho con [/court](https://github.com/alexyc9381/court-skill), un skill gratuito de Claude Code por Alex Chen ([@nocodealex](https://instagram.com/nocodealex))._")
CHARGE = "El caso falla tal como está planteado: no debería seguir adelante como se describe."


# ---------- state ----------

def load_jurors():
    with open(os.path.join(HERE, "jurors.json")) as f:
        return json.load(f)


def run_dir():
    if not os.path.exists(ULTIMO):
        sys.exit("court: sin juicio aún. Ejecuta: court.py init --case-file .court/expediente.md")
    with open(ULTIMO) as f:
        return f.read().strip()


def load_state(rd=None):
    rd = rd or run_dir()
    with open(os.path.join(rd, "state.json")) as f:
        return json.load(f)


def save_state(state):
    with open(os.path.join(state["dir"], "state.json"), "w") as f:
        json.dump(state, f, indent=2)


def jury_size(args):
    if getattr(args, "quick", False):
        return QUICK_JURY
    n = getattr(args, "jury", None) or DEFAULT_JURY
    if n < 3 or n > 12:
        sys.exit("court: el jurado debe ser de 3 a 12 Claudes")
    return n


# ---------- jobs ----------

def jobs(state, phase):
    """Each job: id, brief path, output path."""
    d = state["dir"]
    if phase in ("apertura", "replica"):
        ids = ["fiscalia", "defensa"]
    elif phase == "jurado":
        ids = ["jurado-%02d" % (i + 1) for i in range(len(state["jury"]))]
    elif phase == "juez":
        ids = ["juez"]
    else:
        sys.exit("court: fase desconocida %r (fases: %s)" % (phase, ", ".join(PHASES)))
    out = []
    for jid in ids:
        out.append({
            "id": jid,
            "brief": os.path.abspath(os.path.join(d, "instrucciones", "%s-%s.md" % (phase, jid))),
            "output": os.path.abspath(os.path.join(d, phase, "%s.md" % jid)),
        })
    return out


def done(job):
    p = job["output"]
    return os.path.exists(p) and os.path.getsize(p) > 0


def missing(state, phase):
    return [j for j in jobs(state, phase) if not done(j)]


# ---------- briefs ----------

def _abs(state, *parts):
    return os.path.abspath(os.path.join(state["dir"], *parts))


def brief_text(state, phase, job):
    case = _abs(state, "expediente.md")
    head = ("Eres parte de un juicio organizado por el skill court. No puedes ver la conversación del usuario: "
            "todo lo que sabes está en los archivos indicados abajo. Usa solo lo que consta en el expediente. Nunca inventes "
            "hechos, cifras, citas ni fuentes. Cuando el expediente no dice nada, señala qué falta y por qué importa. "
            "Escribe tu respuesta exactamente en este archivo y en ningún otro:\n\n    %s\n\n"
            "El cargo: %s\n\nEl expediente del caso: %s\n\n" % (job["output"], CHARGE, case))
    if phase == "apertura":
        if job["id"] == "fiscalia":
            return head + (
                "Eres el FISCAL. Construye el argumento más sólido y honesto de que el cargo se sostiene.\n\n"
                "- 3 a 5 cargos numerados. Cada uno nombra una forma concreta en que el caso falla, la evidencia "
                "del expediente (cítala) y el costo si tienes razón.\n"
                "- Ataca el caso tal como el usuario lo escribió, nunca una versión más débil.\n"
                "- Sin insultos, sin rodeos, sin elogios. Máximo 350 palabras.\n")
        return head + (
            "Eres la DEFENSA. Construye el argumento más sólido y honesto de que el cargo NO se sostiene: el caso "
            "debe seguir adelante tal como se describe.\n\n"
            "- 3 a 5 puntos numerados. Cada uno nombra una fortaleza concreta, la evidencia del expediente "
            "(cítala) y por qué supera la objeción evidente.\n"
            "- Defiende el caso tal como el usuario lo escribió. Si una parte no puede defenderse, concédela en una "
            "línea en vez de girarla.\n- Máximo 350 palabras.\n")
    if phase == "replica":
        side, other = ("fiscalia", "defensa") if job["id"] == "fiscalia" else ("defensa", "fiscalia")
        side_es = "FISCALÍA" if side == "fiscalia" else "DEFENSA"
        return head + (
            "Eres la %s. Lee la declaración de apertura del otro lado:\n\n    %s\n\n"
            "Responde cada uno de sus puntos numerados en orden: di si sobrevive y por qué, en una o dos "
            "oraciones cada uno. Luego nombra el único punto que el jurado debe decidir. Máximo 250 palabras.\n"
            % (side_es, _abs(state, "apertura", other + ".md")))
    if phase == "jurado":
        idx = int(job["id"].split("-")[1]) - 1
        juror = state["jury"][idx]
        record = "\n".join("    " + _abs(state, p, s + ".md")
                           for p in ("apertura", "replica") for s in ("fiscalia", "defensa"))
        return head + (
            "Eres el JURADO %d de %d: %s. %s\n\n"
            "Lee el expediente del caso y los cuatro alegatos:\n\n%s\n\n"
            "Decide por tu cuenta: nunca verás a los otros jurados. No le debes nada al caso. Votar a favor "
            "para ser amable, o en contra para parecer duro, es desacato. Juzga con tus propios ojos "
            "tal como se describió arriba.\n\n"
            "Escribe exactamente estas cuatro líneas y nada más:\n\n"
            "VOTO: CULPABLE o NO CULPABLE\n"
            "RAZÓN: una oración, en tu propia voz\n"
            "HECHO DECISIVO: el único hecho del expediente que decidió tu voto\n"
            "CAMBIARÍA SI: el único cambio en el caso que te haría votar al otro lado\n"
            % (idx + 1, len(state["jury"]), juror["name"], juror["lens"], record))
    if phase == "juez":
        return head + (
            "Eres el JUEZ. El jurado votó y no puedes revertir el resultado. Lee el expediente del caso, los "
            "cuatro alegatos en %s y %s, el voto de cada jurado en %s y el conteo en %s.\n\n"
            "Escribe estas secciones, en lenguaje claro, para alguien que nunca ha visto un tribunal:\n\n"
            "## Cargos que prosperaron\nLas 3 objeciones más citadas por los jurados, cada una en una oración, "
            "con cuántos jurados se apoyaron en ella.\n\n"
            "## Lo que la defensa acertó\nLos 2 puntos más fuertes a favor del caso.\n\n"
            "## Condiciones para la absolución\nLos 3 cambios específicos que voltearían más votos, construidos "
            "a partir de las líneas CAMBIARÍA SI de los jurados. Cada uno es algo que el usuario puede hacer "
            "esta semana.\n\n"
            "## La sentencia\nUn párrafo breve con voz de juez: qué debe hacer el usuario a continuación.\n\n"
            "Máximo 250 palabras. No repitas el conteo de votos: se imprime encima de tu sentencia.\n"
            % (_abs(state, "apertura"), _abs(state, "replica"), _abs(state, "jurado"),
               _abs(state, "conteo.json")))
    raise ValueError(phase)


# ---------- votes ----------

VOTE_RE = re.compile(r"^\s*\**VOTO\**\s*:\s*\**\s*(NO\s+CULPABLE|CULPABLE)", re.I | re.M)
FIELD_RE = r"^\s*\**%s\**\s*:\s*(.+)$"


def parse_vote(text):
    m = VOTE_RE.search(text or "")
    if not m:
        return None
    vote = "NO CULPABLE" if "NO" in m.group(1).upper() else "CULPABLE"
    out = {"vote": vote}
    for key, name in (("reason", "RAZÓN"), ("fact", "HECHO DECISIVO"), ("flip", "CAMBIARÍA SI")):
        f = re.search(FIELD_RE % name, text, re.I | re.M)
        out[key] = f.group(1).strip().strip("*").strip() if f else ""
    return out


def tally(state):
    rows = []
    for j, juror in zip(jobs(state, "jurado"), state["jury"]):
        text = open(j["output"]).read() if done(j) else ""
        v = parse_vote(text)
        rows.append({"juror": juror["name"], "vote": v["vote"] if v else "SIN VOTO",
                     "reason": v["reason"] if v else "", "fact": v["fact"] if v else "",
                     "flip": v["flip"] if v else ""})
    guilty = sum(1 for r in rows if r["vote"] == "CULPABLE")
    not_guilty = sum(1 for r in rows if r["vote"] == "NO CULPABLE")
    if guilty > not_guilty:
        verdict = "CULPABLE"
    elif not_guilty > guilty:
        verdict = "NO CULPABLE"
    else:
        verdict = "JURADO DIVIDIDO"
    result = {"verdict": verdict, "guilty": guilty, "not_guilty": not_guilty,
              "no_vote": len(rows) - guilty - not_guilty, "jurors": rows}
    with open(os.path.join(state["dir"], "conteo.json"), "w") as f:
        json.dump(result, f, indent=2)
    return result


def verdict_line(t):
    if t["verdict"] == "JURADO DIVIDIDO":
        return "JURADO DIVIDIDO, %d a %d" % (t["guilty"], t["not_guilty"])
    big, small = (t["guilty"], t["not_guilty"]) if t["verdict"] == "CULPABLE" else (t["not_guilty"], t["guilty"])
    return "%s, %d a %d" % (t["verdict"], big, small)


def render(state):
    t = tally(state)
    case = open(os.path.join(state["dir"], "expediente.md")).read().strip()
    first = case.splitlines()[0].lstrip("# ").strip() if case else "(caso vacío)"
    judge = jobs(state, "juez")[0]
    judgment = open(judge["output"]).read().strip() if done(judge) else "_El juez aún no ha fallado._"
    lines = ["# El veredicto: %s" % verdict_line(t), "",
             "**El caso:** %s" % first, "", "**El cargo:** %s" % CHARGE, "",
             "## Cómo votó el jurado", "", "| Jurado | Voto | Por qué |", "|---|---|---|"]
    for r in t["jurors"]:
        lines.append("| %s | %s | %s |" % (r["juror"], r["vote"], r["reason"].replace("|", "/")))
    lines += ["", judgment, "",
              "_El juicio completo está en %s: los alegatos de apertura, las réplicas y el voto de cada jurado._"
              % os.path.abspath(state["dir"]), "", CREDIT]
    text = "\n".join(lines) + "\n"
    with open(os.path.join(state["dir"], "VEREDICTO.md"), "w") as f:
        f.write(text)
    return text


# ---------- commands ----------

def cmd_plan(args):
    n = jury_size(args)
    calls = 2 + 2 + n + 1
    print("jurado de %d: 2 declaraciones de apertura, 2 réplicas, %d jurados, 1 juez = %d llamadas a sub-agentes"
          % (n, n, calls))


def cmd_init(args):
    n = jury_size(args)
    if not os.path.exists(args.case_file):
        sys.exit("court: expediente no encontrado: %s" % args.case_file)
    case = open(args.case_file).read().strip()
    if not case:
        sys.exit("court: el expediente está vacío")
    seed = args.seed if args.seed is not None else random.randrange(1, 10 ** 6)
    jurors = load_jurors()
    rng = random.Random(seed)
    jury = jurors[:] if n == len(jurors) else rng.sample(jurors, n)
    rd = os.path.join(ROOT, time.strftime("%Y%m%d-%H%M%S"))
    for sub in ("instrucciones", "apertura", "replica", "jurado", "juez"):
        os.makedirs(os.path.join(rd, sub), exist_ok=True)
    with open(os.path.join(rd, "expediente.md"), "w") as f:
        f.write(case + "\n")
    state = {"dir": rd, "seed": seed, "jury": jury, "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
    save_state(state)
    with open(ULTIMO, "w") as f:
        f.write(rd)
    print("court: juicio abierto en %s (jurado de %d, semilla %d)" % (rd, n, seed))
    print("siguiente: python3 court.py prompts apertura")


def cmd_prompts(args):
    state = load_state()
    todo = missing(state, args.phase)
    for j in jobs(state, args.phase):
        with open(j["brief"], "w") as f:
            f.write(brief_text(state, args.phase, j))
    if not todo:
        print("court: %s está completo. Ejecuta: court.py next" % args.phase)
        return
    for w in range(0, len(todo), WAVE):
        print("ola %d:" % (w // WAVE + 1))
        for j in todo[w:w + WAVE]:
            print("  %s  brief=%s" % (j["id"], j["brief"]))
    print("Lanza una llamada a Agent por tarea, una ola a la vez. Instrucción: "
          "\"Lee <brief> y síguelo exactamente. Es tu instrucción completa.\"")


def cmd_check(args):
    state = load_state()
    todo = missing(state, args.phase)
    if not todo:
        print("court: %s completo" % args.phase)
    for j in todo:
        print("falta: %s -> %s" % (j["id"], j["output"]))


def cmd_next(args):
    state = load_state()
    for phase in PHASES:
        if missing(state, phase):
            if phase == "juez":
                t = tally(state)
                print("court: el jurado votó %s." % verdict_line(t))
            print("siguiente fase: %s. Ejecuta: python3 court.py prompts %s" % (phase, phase))
            return
    print("court: el juicio ha terminado. Ejecuta: python3 court.py render")


def cmd_tally(args):
    state = load_state()
    t = tally(state)
    print(verdict_line(t))


def cmd_render(args):
    state = load_state()
    sys.stdout.write(render(state))


def main(argv=None):
    p = argparse.ArgumentParser(prog="court.py")
    sub = p.add_subparsers(dest="cmd")
    pl = sub.add_parser("plan")
    pl.add_argument("--jury", type=int)
    pl.add_argument("--quick", action="store_true")
    pi = sub.add_parser("init")
    pi.add_argument("--case-file", required=True)
    pi.add_argument("--jury", type=int)
    pi.add_argument("--quick", action="store_true")
    pi.add_argument("--seed", type=int)
    for name in ("prompts", "check"):
        sp = sub.add_parser(name)
        sp.add_argument("phase", choices=PHASES)
    for name in ("next", "tally", "render"):
        sub.add_parser(name)
    args = p.parse_args(argv)
    if not args.cmd:
        p.print_help()
        return 1
    {"plan": cmd_plan, "init": cmd_init, "prompts": cmd_prompts, "check": cmd_check,
     "next": cmd_next, "tally": cmd_tally, "render": cmd_render}[args.cmd](args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
