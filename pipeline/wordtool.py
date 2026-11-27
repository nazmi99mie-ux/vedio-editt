import json, sys, glob

def load(S):
    segs = []
    for f in [f"{S}/work/large.jsonl", f"{S}/work/large2.jsonl", f"{S}/work/large3.jsonl"]:
        try:
            for l in open(f):
                d = json.loads(l)
                d["src"] = f
                segs.append(d)
        except FileNotFoundError:
            pass
    return segs


def words(S, a, b, prefer="large3"):
    segs = load(S)
    # prefer large2 segments where they cover the range
    p = [s for s in segs if s["src"].endswith(prefer if prefer.endswith(".jsonl") else prefer + ".jsonl") and s["s"] < b and s["e"] > a]
    p2 = [s for s in segs if s["src"].endswith("large2.jsonl") and s["s"] < b and s["e"] > a]
    use = p if p else p2 if p2 else [s for s in segs if s["s"] < b and s["e"] > a]
    out = []
    for s in use:
        for w in s["w"]:
            if a <= w[0] < b:
                out.append([w[0], w[1], w[2].strip()])
    out.sort()
    return out


if __name__ == "__main__":
    S = sys.argv[1]
    a, b = float(sys.argv[2]), float(sys.argv[3])
    for w in words(S, a, b):
        print(f"{w[0]:.2f}-{w[1]:.2f} {w[2]}")
