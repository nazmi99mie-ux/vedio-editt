"""Build work/script.json from a shot plan (plan.py module path in argv[2]).

Each shot: {"r": [(a,b),...], "txt": "corrected words aligned 1:1 with source words", ...shot options}
txt tokens: "_" drops the word (cut), "*w" emphasis, "**w" strong emphasis (zoom punch + glow),
"|w" forces a cut before the word, "a+b" displays several words joined by spaces for one source word,
"~" merges the source word into the previous token (display nothing, keep audio).
"""
import json, sys, runpy
sys.path.insert(0, sys.argv[1] + "/scripts")
from wordtool import words

S = sys.argv[1]
plan = runpy.run_path(sys.argv[2])["SHOTS"]
shots = []
bad = False
for i, sh in enumerate(plan):
    ws = []
    for (a, b) in sh["r"]:
        ws += words(S, a, b, sh.get("src", "large3"))
    toks = sh.get("txt", "").split()
    if len(toks) != len(ws):
        bad = True
        print(f"--- shot {i}: {len(toks)} tokens vs {len(ws)} words")
        for k, w in enumerate(ws):
            print(f"  {k:3d} {w[0]:.2f}-{w[1]:.2f} {w[2]}  ->  {toks[k] if k < len(toks) else '??'}")
        continue
    out = []
    force = False
    for tok, w in zip(toks, ws):
        if tok == "_":
            force = True
            continue
        if tok == "~":
            if out:
                out[-1][1] = w[1]
            continue
        em = 0
        cut = tok.startswith("|") or force
        tok = tok.lstrip("|")
        if tok.startswith("**"):
            em, tok = 2, tok[2:]
        elif tok.startswith("*"):
            em, tok = 1, tok[1:]
        tok = tok.replace("+", " ")
        out.append([w[0], w[1], ("|" if cut else "") + tok, em])
        force = False
    for m in sh.get("manual", []):
        mm = list(m) + [0] * (4 - len(m))
        out.append([mm[0], mm[1], mm[2], mm[3]])
    out.sort(key=lambda w: w[0])
    d = {k: v for k, v in sh.items() if k not in ("r", "txt", "src", "manual")}
    d["words"] = out
    shots.append(d)
if bad:
    sys.exit(1)
json.dump({"shots": shots}, open(f"{S}/work/script.json", "w"), ensure_ascii=False, indent=1)
print("script ok", len(shots), "shots")
