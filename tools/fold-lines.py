#!/usr/bin/env python3
"""Folds lines of Blood that are wider than 100 letters, the way Blood's own source has them. `blood fmt` does not
exist yet (0.0.25: "formatting is not implemented yet"); when it does, this goes.

    tools/fold-lines.py                # all of src/
    tools/fold-lines.py --check        # changes nothing, and names the lines that are too wide
    tools/fold-lines.py FILE.blood …

Lines that have room are left as they were written. What cannot be broken, such as a long text, stays wide.
Nothing but line breaks is changed, and the commas and semicolons that they stand for: it checks that itself.
"""
import functools, re, sys
from pathlib import Path

WIDE = 100
CLOSE = {"(": ")", "[": "]", "{": "}"}
CONTROL = {"if", "while", "for", "match", "else", "loop"}


class Raw(ValueError):
    """A raw text that goes on in the next line; it ends with a quote and these."""


def string_end(t, i):
    """Where the text that begins at i ends; it may hold ${…}, and that further texts."""
    i += 1
    while i < len(t):
        if t[i] == "\\":
            i += 2
        elif t[i] == '"':
            return i + 1
        elif t.startswith("${", i):
            depth, i = 1, i + 2
            while depth:
                if i >= len(t): raise ValueError("a text without an end")
                if t[i] == '"': i = string_end(t, i); continue
                depth += {"{": 1, "}": -1}.get(t[i], 0)
                i += 1
        else:
            i += 1
    raise ValueError("a text without an end")


def tokens(t):
    """(word, whether a space was before it)"""
    out, i, space = [], 0, False
    while i < len(t):
        if t[i].isspace():
            space, i = True, i + 1
            continue
        if t.startswith("//", i): j = len(t)
        elif m := re.match(r'r(#*)"', t[i:]):
            j = t.find('"' + m[1], i + len(m[0])) + 1 + len(m[1])
            if j == len(m[1]): raise Raw(m[1])
        elif t[i] == '"': j = string_end(t, i)
        elif m := re.match(r"b?'(\\.[^']*|[^\\'])'", t[i:]): j = i + len(m[0])
        elif m := re.match(r"\w+", t[i:]): j = i + len(m[0])
        elif t[i:i + 2] in ("&&", "||", "=>", "->", "==", "!=", "<=", ">=", "..", "::"): j = i + 2
        else: j = i + 1
        out.append((t[i:j], space))
        i, space = j, False
    return out


def text(ts): return "".join((" " if s and i else "") + w for i, (w, s) in enumerate(ts))


def pairs(ts):
    """The brackets that open and close here."""
    stack, out = [], {}
    for i, (w, _) in enumerate(ts):
        if w in CLOSE: stack.append(i)
        elif w in CLOSE.values() and stack:
            if CLOSE[ts[stack[-1]][0]] != w: raise ValueError("brackets that do not match")
            out[stack.pop()] = i
    return out


def split(ts, at):
    """Apart at these words, outside of all brackets."""
    pair, out, now, i = pairs(ts), [], [], 0
    while i < len(ts):
        if i in pair:
            now += ts[i:pair[i] + 1]
            i = pair[i] + 1
            continue
        if ts[i][0] in at:
            out.append(now)
            now = []
        else: now.append(ts[i])
        i += 1
    return [x for x in out + [now] if x]


def flat(ts, end):
    """The words outside of brackets before `end`, with their places."""
    pair, out, i = pairs(ts), [], 0
    while i < end:
        if i in pair and pair[i] < end: i = pair[i]
        else: out.append((i, ts[i][0]))
        i += 1
    return out


def kind(ts, i, pair):
    """What the brace at i holds: a `block`, a `match`, a `closure`, the `fields` of a value, or a `set` of effects."""
    inner = [w for w, _ in ts[i + 1:pair[i]]]
    before = ts[i - 1][0] if i else ""
    if before == "needs": return "set"
    # Its own surroundings only.
    start = max([a for a, b in pair.items() if a < i and b > i] + [-1]) + 1
    near = [w for _, w in flat(ts[start:i], i - start)]
    for x in (",", ";", "=>", "="):
        if x in near and x != "=>": near = near[len(near) - near[::-1].index(x):]
    head = near[len(near) - 1 - next((k for k, w in enumerate(reversed(near)) if w in CONTROL), len(near) - 1):] if near else []
    named = re.match(r"[A-Z]\w*$", before)
    after = ts[pair[i] + 1][0] if pair[i] + 1 < len(ts) else ""
    if "fn" in near and before != "=": return "block"
    if head and head[0] in CONTROL and "{" not in head:
        if named and after in ("{", "&&", "||", ")", "=="): return "fields"
        return "match" if head[0] == "match" else "block"
    if named or before in ("struct", "enum"): return "fields"
    if re.match(r"((mut|move) )?\w+( , ((mut|move) )?\w+)* =>", " ".join(inner)): return "closure"
    return "block"


def fill(parts, indent, join):
    """As many of them on a line as have room."""
    out = []
    for i, x in enumerate(parts):
        x += "," if join and i < len(parts) - 1 else ""
        if out and len(out[-1]) + 1 + len(x) <= WIDE: out[-1] += " " + x
        else: out.append(" " * indent + x)
    return out


def inside(ts, i, pair, what, indent):
    """The lines of what a bracket holds, or None if it is not one to break."""
    inner = list(ts[i + 1:pair[i]])
    if not inner: return None
    if what == "closure": inner = inner[[w for w, _ in inner].index("=>") + 1:]
    if not inner: return None
    if what in ("block", "closure"):
        parts = split(inner, {";"})
        if any(x[0][0] in "([-*&" for x in parts[1:]): return None
        return [l for x in parts for l in fold(tuple(x), indent)]
    if what == "set": return None
    parts = split(inner, {","})
    # `for` in a list of what it makes.
    if ts[i][0] == "[" and len(parts) == 1 and any(w == "for" for _, w in flat(inner, len(inner))):
        at = next(k for k, w in flat(inner, len(inner)) if w == "for")
        return fold(tuple(inner[:at]), indent) + fold(tuple(inner[at:]), indent)
    whole = " " * indent + text(inner)
    if what == "match": return [l for x in parts for l in fold(tuple(x), indent)]
    if len(whole) + (ts[i][0] != "{") <= WIDE: return [whole.rstrip(",") + ("," if ts[i][0] == "(" and len(parts) > 1 else "")]
    if ts[i][0] == "(" and len(parts) > 4 and all(len(text(x)) <= 70 for x in parts):
        out = fill([text(x) for x in parts], indent, True)
        if all(len(l) < WIDE for l in out): return out[:-1] + [out[-1] + ","]
    if ts[i][0] == "[" and all(len(text(x)) <= 45 for x in parts): return fill([text(x) for x in parts], indent, True)
    out = []
    for x in parts:
        some = fold(tuple(x), indent)
        # Fields need no comma at the end of a line.
        if ts[i][0] != "{": some[-1] += "," if len(parts) > 1 else ""
        out += some
    return out


def cost(lines): return len(lines) + sum(200 + len(l) - WIDE for l in lines if len(l) > WIDE)


@functools.lru_cache(maxsize=None)
def fold_(ts, indent):
    whole = " " * indent + text(ts)
    if len(whole) <= WIDE: return [whole]
    pair = pairs(ts)
    top = [i for i in pair if not any(a < i < b for a, b in pair.items())]
    kinds = {i: kind(ts, i, pair) if ts[i][0] == "{" else "" for i in pair}
    # Blocks first: every one of them, so that `if` and `else` look alike.
    blocks = [i for i in top if kinds[i] in ("block", "closure", "match")]
    if blocks:
        out, head = [], []
        at = 0
        for i in blocks:
            some = inside(ts, i, pair, kinds[i], indent + 4)
            if some is None: continue
            cut = i + 1
            if kinds[i] == "closure": cut += [w for w, _ in ts[cut:]].index("=>") + 1
            out += fold(tuple(ts[at:cut]), indent) + some
            at = pair[i]
        if out: return out + fold(tuple(ts[at:]), indent)
    options, extra = [[whole]], {}
    # Conditions: the next line begins with what joins them.
    words = flat(ts, len(ts))
    for join in (("||",), ("||", "&&"), ("&&",)):
        at = [i for i, w in words if w in join and i and ts[i - 1][0] not in ("(", ",", "=", "=>")]
        if not at or (join == ("&&",) and any(w == "||" for _, w in words)): continue
        parts = [ts[a:b] for a, b in zip([0] + at, at + [len(ts)])]
        out = fold(tuple(parts[0]), indent)
        for x in parts[1:]:
            t = text(x)
            if len(out[-1]) + 1 + len(t) <= WIDE: out[-1] += " " + t
            else: out += [l for l in fold(tuple(x), indent + 4)]
        options.append(out)
    # One bracket, whose neighbours stay on the lines of its ends.
    for i in pair:
        if pair[i] == i + 1 or (kinds[i] not in ("", "fields", "match")): continue
        holders = [a for a, b in pair.items() if a < i and b > pair[i]]
        if any(kinds[a] in ("block", "closure", "match", "set") for a in holders): continue
        # What holds it stays on one line with it only if it is the last there; and fields are broken all together.
        if any(kinds[a] == "fields" or len(split(ts[pair[i] + 1:pair[a]], {","})) > 0 and "," in [w for _, w in flat(ts[pair[i] + 1:pair[a]], pair[a] - pair[i] - 1)] for a in holders):
            continue
        if any(ts[a][0] == "[" and len(split(ts[a + 1:pair[a]], {","})) > 1 for a in holders): continue
        head, tail = " " * indent + text(ts[:i + 1]), tuple(ts[pair[i]:])
        if len(head) > WIDE: continue
        # An index is no place to break, nor what a name of a type is given.
        if ts[i][0] == "[" and i and not ts[i][1] and ts[i - 1][0] not in ("(", "["): continue
        if ts[i][0] == "(" and i and ts[i][1] and not holders and ts[i - 1][0] in ("&&", "||", "is", "in"): continue
        some = inside(ts, i, pair, kinds[i], indent + 4)
        if some is None: continue
        lines = [head] + some + fold(tail, indent)
        few = len(text(ts[i + 1:pair[i]])) < 24
        options.append(lines)
        # A bracket within brackets, or around next to nothing, is broken only if nothing else can be.
        extra[len(options) - 1] = 3 * few + (2 * len(holders) if ts[i][0] == "(" else 0)
    # A line of a long list.
    if len(split(ts, {","})) > 1 and len(pair) * 2 == sum(w in "()[]{}" for w, _ in ts):
        if not {w for _, w in words} & (CONTROL | {"let", "fn", "=>", "assert"}):
            parts = [text(x) for x in split(ts, {","})]
            if ts[-1][0] == ",": parts[-1] += ","
            options.append(fill(parts, indent, True))
    return options[min(range(len(options)), key=lambda n: cost(options[n]) + extra.get(n, 0))]


def fold(ts, indent): return list(fold_(tuple(ts), indent))


def comment(lines):
    """Comments, line after line of the same kind, with their words moved to where there is room."""
    lead = re.match(r"\s*//[/!]?", lines[0])[0]
    words = " ".join(l[len(lead):].strip() for l in lines).split(" ")
    out = [lead]
    for w in words:
        if len(out[-1]) + 1 + len(w) > WIDE and out[-1] != lead: out.append(lead)
        out[-1] += " " + w
    return out


def chains(lines):
    """`else` on a line of its own goes up to the brace before it, if one of its lines has to be broken."""
    out, i = [], 0
    while i < len(lines):
        n = i + 1
        while n < len(lines) and lines[n].strip().startswith("else ") and lines[n - 1].endswith("}"): n += 1
        some = lines[i:n]
        if len(some) > 1 and any(len(l) > WIDE for l in some): some = [" ".join([some[0]] + [l.strip() for l in some[1:]])]
        out += some
        i = n
    return out


def folded(t):
    lines, out, i, raw = chains(t.split("\n")), [], 0, None
    while i < len(lines):
        l = lines[i]
        # A raw text of several lines is not ours to touch.
        if raw is not None:
            if '"' + raw in l: raw = None
            out.append(l)
            i += 1
            continue
        if re.match(r"\s*// ---- .* -+$", l):
            out.append(l[:WIDE])
            i += 1
            continue
        if m := re.match(r"\s*//[/!]?(?= )", l):
            plain = lambda x: x.startswith(m[0] + " ") and not re.match(r"\s*//[/!]? (\s|[-|#`]|\d+\.)", x)
            n = i + 1
            if len(l) > WIDE and "----" not in l:
                while plain(l) and n < len(lines) and plain(lines[n]): n += 1
                out += comment(lines[i:n])
            else: out.append(l)
            i = n
            continue
        i += 1
        try: ts = tokens(l.strip())
        except ValueError as e:
            if isinstance(e, Raw): raw = e.args[0]
            out.append(l)
            continue
        if len(l) <= WIDE:
            out.append(l)
            continue
        indent = len(l) - len(l.lstrip())
        if ts[-1][0].startswith("//"):
            out += comment([" " * indent + ts[-1][0]])
            ts = ts[:-1]
        out += fold(tuple(ts), indent)
    return "\n".join(out)


def same(a, b):
    """The same words in the same order, whatever the lines."""
    def words(t):
        code, said = [], []
        for l in t.split("\n"):
            try: some = [w for w, _ in tokens(l.strip())]
            except ValueError: some = [l]
            for w in some: (said if w.startswith("//") else code).append(w)
        return [w for w in code if w not in ",;"], " ".join(re.sub(r"^//[/!]?", "", w) for w in said).split()
    x, y = words(a), words(b)
    return x[0] == y[0] and [w.strip("-") for w in sorted(x[1])] == [w.strip("-") for w in sorted(y[1])]


if __name__ == "__main__":
    here = Path(__file__).resolve().parent.parent
    check = "--check" in sys.argv
    files = [Path(x) for x in sys.argv[1:] if x != "--check"] or sorted((here / "src").glob("*.blood"))
    wrong = 0
    for f in files:
        old = f.read_text()
        new = folded(old)
        if not same(old, new): sys.exit(f"fold-lines.py: {f} would say something else. Nothing was written to it.")
        if new == old: continue
        if check:
            wrong += 1
            print(f"{f}: has lines to fold")
        else: f.write_text(new)
    sys.exit(1 if wrong else 0)
