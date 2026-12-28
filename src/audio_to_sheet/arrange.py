"""Bước 2, soạn và khắc: core.json → source.pdf, score.mei, score.mid, score.json, p*.webp, thumb.webp.
Cấp: de | vua | kho | goc (chép sát bản đàn). Kiểu: ballad | pop | bossa. Đơn vị thời gian: 12 tick = 1 phách."""
import sys, os, json, re, math
import numpy as np
from .lang import L
LV = {'de': ('Dễ', 'Easy'), 'vua': ('Vừa', 'Medium'), 'kho': ('Khó', 'Hard'), 'goc': ('Sát bản đàn', 'Literal')}; ST = {'ballad': 'Ballad', 'pop': 'Pop', 'bossa': 'Bossa'}
FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
QUAL = {'': (0, 4, 7), 'm': (0, 3, 7), '7': (0, 4, 7, 10), 'maj7': (0, 4, 7, 11), 'm7': (0, 3, 7, 10), 'sus4': (0, 5, 7), 'dim': (0, 3, 6)}


# ---------- khớp lưới nhịp
class Grid:
    def __init__(s, c, fix):
        b, pos, m = np.array(c['beats']), list(c['pos']), c['meter']; ch = list(c['chords']); f = fix or {}
        if f.get('meter') in (2, 3, 4) and f['meter'] != m: m = f['meter']; z = pos.index(0) if 0 in pos else 0; pos = [(i - z) % m for i in range(len(b))]
        mul = f.get('mul', 1); iv = float(np.median(np.diff(b)))
        if 'mul' not in f: mul = .5 if m == 4 and 60 / iv > 176 else 2 if 60 / iv < 48 else 1
        if mul == 2: b = np.append(np.stack([b, np.append((b[:-1] + b[1:]) / 2, b[-1] + iv / 2)], 1).ravel(), []); ch = [x for x in ch for _ in (0, 1)]; pos = [(2 * p + j) % m for p in pos for j in (0, 1)] if m % 2 == 0 else [(i - 2 * pos.index(0)) % m for i in range(len(b))]
        if mul == .5: q = pos.index(0) if 0 in pos else 0; z = q % 2; b, ch = b[z::2], ch[z::2]; pos = [(i - (q - z) // 2) % m for i in range(len(b))]
        sh = f.get('shift', 0) % m; pos = [(p + sh) % m for p in pos]
        s.b, s.pos, s.m, s.ch, s.mul = b, pos, m, ch, mul; s.iv = float(np.median(np.diff(b))); s.bpm = 60 / s.iv

    def beat(s, t):  # giây → phách (số thực)
        b = s.b
        if t <= b[0]: return (t - b[0]) / s.iv
        if t >= b[-1]: return len(b) - 1 + (t - b[-1]) / s.iv
        return float(np.interp(t, b, np.arange(len(b))))

    def sec(s, x):
        n = len(s.b); return float(s.b[0] + x * s.iv if x < 0 else s.b[-1] + (x - n + 1) * s.iv if x > n - 1 else np.interp(x, np.arange(n), s.b))


def quant(ons, comp, lev):
    """Mỗi phách chọn một lưới (đơn, kép, chùm ba) có tổng lệch nhỏ nhất, phạt lưới dày. Trả vị trí tick cho từng nốt."""
    by = {}; T = [0] * len(ons)
    for i, x in enumerate(ons): by.setdefault(math.floor(x + 1 / 14), []).append(i)
    G = [([0], 0), ([0, 4, 8], .0), ([0, 2, 4, 6, 8, 10], .05)] if comp else [([0], 0), ([0, 6], .012), ([0, 3, 6, 9], .035), ([0, 4, 8], .05)]
    if lev == 'de': G = G[:2]
    for k, I in by.items():
        f = [(ons[i] - k) * 12 for i in I]; best = None
        for g, pen in G:
            q = [min(g + [12], key=lambda v: abs(v - z)) for z in f]; clash = len(set(round(z) for z in f)) - len(set(q)) if lev != 'de' else 0
            e = float(np.mean([min(1.5, abs(a - z) / 3) ** 2 for a, z in zip(q, f)])) * .35 + pen + .03 * max(0, clash)
            if best is None or e < best[0]: best = (e, q)
        for i, q in zip(I, best[1]): T[i] = k * 12 + q
    return T


def is_comp(ons):
    f = np.array([x % 1 for x in ons]); near = lambda v: (np.abs(f - v) < .07).sum(); t = near(1 / 3) + near(2 / 3); d = near(.5) + near(.25) + near(.75); return bool(len(f) > 24 and t > 2.2 * d and t > .15 * len(f))


# ---------- viết trường độ
def spell(comp, a, e, bar, trip=()):
    """Cắt [a,e) (tick trong ô) thành các nốt viết được: (đầu, dài, dur, chấm, liên ba)."""
    o = []
    while a < e:
        r, L = a % 12, e - a
        if comp:
            C = [(48, '1', 1, a == 0), (24, '2', 1, r == 0), (12, '4', 1, r == 0), (8, '4', 0, r in (0, 4)), (6, '8', 1, r == 0), (4, '8', 0, r % 4 == 0), (2, '16', 0, True)]
        elif a // 12 in trip and (r or L < 12): C = [(8, '4', 0, r in (0, 4)), (4, '8', 0, r % 4 == 0)]
        else:
            nt = lambda n: not any(q in trip for q in range(a // 12, (a + n - 1) // 12 + 1))
            C = [(48, '1', 0, a == 0), (36, '2', 1, a in (0, 12) and nt(36)), (24, '2', 0, r == 0 and (bar == 36 or a % 24 == 0 or a == 12) and nt(24)), (18, '4', 1, r in (0, 6) and nt(18)), (12, '4', 0, (r == 0 or r == 6 and a % 24 == 6 or r == 6 and bar == 36) and nt(12)), (9, '8', 1, r in (0, 3)), (6, '8', 0, r in (0, 6) or r == 3), (3, '16', 0, r % 3 == 0)]
        for n, d, dot, ok in C:
            if ok and n <= L: break
        else: n, d, dot = min(L, 12 - r), '16', 0
        t = not comp and a // 12 in trip and (r or L < 12); o.append((a, n, d, dot, t)); a += n
    return o


# ---------- tên nốt theo hoá biểu
def speller(tonic, mode, giang=4):
    maj = (tonic + (3 if mode == 'minor' else 0)) % 12; k = {0: 0, 7: 1, 2: 2, 9: 3, 4: 4, 11: 5, 6: 6, 1: -5, 8: -4, 3: -3, 10: -2, 5: -1}[maj]; lo = k - (min(3, giang) if mode == 'minor' else giang); tab = {(l * 7) % 12: l for l in range(lo, lo + 12)}
    st = 'FCGDAEB'
    def f(p): l = tab[p % 12]; n = st[(l + 1) % 7]; a = (l + 1) // 7; o = (p - a) // 12 - 1; return n.lower(), a, o
    return k, f


def shape(c, r0):  # các bậc hợp âm tính từ gốc
    r, q = c; iv = QUAL[q]; return dict(R=r0, t=r0 + iv[1], f=r0 + iv[2], v=r0 + (iv[3] if len(iv) > 3 else 12), o=r0 + 12, T=r0 + 12 + iv[1], F=r0 + 12 + iv[2], L=r0 - 12)


def lh_pattern(level, style, n, comp, bpm, meter):
    """Tay trái cho n phách cùng một hợp âm: [(tick, dài, bậc)]."""
    N = n * 12; o = []
    if level == 'de':
        if style == 'ballad' or n == 1: return [(0, N, 'R')]
        if style == 'pop': return [(i * 12, min(24, N - i * 12), 'Rf') for i in range(0, n, 2)] if meter != 3 else [(0, N, 'Rf')]
        return [(i * 12, min(24, N - i * 12), 'R' if i % 4 == 0 else 'f') for i in range(0, n, 2)]
    if comp:
        seq = ['R', 'f', 'o', 'T', 'o', 'f'] if style == 'ballad' else ['R', 'fo', 'fo', 'f', 'to', 'to'] if style == 'pop' else ['R', 'tv', 'tv', 'f', 'tv', 'tv']
        if level == 'kho': seq = ['R', 'f', 'o', 'T', 'F', 'T', 'o', 'f'][:6] if style == 'ballad' else [('LR' if s == 'R' else s) for s in seq]
        return [(i * 4, 4, seq[i % 6]) for i in range(n * 3)]
    if meter == 3 and n == 3:
        if style == 'ballad': return [(i * 6, 6, s) for i, s in enumerate(['R', 'f', 'o', 'T', 'o', 'f'])]
        w = 'tfv' if style == 'bossa' else 'tfo'; return [(0, 12, 'LR' if level == 'kho' else 'R'), (12, 12, w), (24, 12, w)]
    if style == 'ballad':
        if level == 'kho' and bpm < 88: seq = ['L', 'R', 'f', 'o', 'T', 'o', 'f', 'R', 'L', 'R', 'f', 'o', 'T', 'F', 'T', 'o']; return [(i * 3, 3, seq[i % 16]) for i in range(n * 4)]
        seq = ['R', 'f', 'o', 'T', 'F', 'T', 'o', 'f'] if level == 'kho' else ['R', 'f', 'o', 'f', 'T', 'f', 'o', 'f']; return [(i * 6, 6, seq[i % 8]) for i in range(n * 2)]
    if style == 'pop':
        if level == 'kho': return [(i * 6, 6, ['LR', 'tfo', 'f', 'tfo'][i % 4]) for i in range(n * 2)]
        return [(i * 12, 12, ['R', 'tfo', 'f', 'tfo'][i % 4]) for i in range(n)]
    for i in range(0, n, 4):
        k = min(4, n - i) * 12
        for a, d, s in ([(0, 18, 'R'), (18, 12, 'tv'), (30, 6, 'f'), (36, 6, 'tv'), (42, 6, 'tv')] if level == 'kho' else [(0, 18, 'R'), (18, 6, 'tv'), (24, 12, 'f'), (36, 12, 'tv')]):
            if a < k: o.append((i * 12 + a, min(d, k - a), s))
    return o


def best_key(c):
    """Giọng theo nốt thật trên sheet: hoá biểu nào phủ nhiều nốt nhất, rồi chọn trưởng hay thứ theo hợp âm."""
    h = np.zeros(12)
    for a, b, p, *_ in c['inst'] + c['melody'] * 2: h[p % 12] += min(b - a, 1)
    h /= h.sum() + 1e-9; q = np.zeros(12); R = np.zeros((12, 2))
    for x in c['chords']:
        if x:
            for v in QUAL[x[1]][:3]: q[(x[0] + v) % 12] += 1
            R[x[0], 1 if x[1] in ('m', 'm7', 'dim') else 0] += 1
    q /= q.sum() + 1e-9; w = h + q; R /= R.sum() + 1e-9; cs = [x for x in c['chords'] if x]; end = cs[-1] if cs else None; best = None
    for k in range(12):
        dia = sum(w[(k + v) % 12] for v in (0, 2, 4, 5, 7, 9, 11))
        for t, m in ((k, 0), ((k + 9) % 12, 1)):
            e = dia + .35 * R[t, m] + .1 * R[(t + 7) % 12].sum() + (.05 if end and end[0] == t else 0) + (.12 * h[(t + 11) % 12] if m else 0)
            if best is None or e > best[0]: best = (e, t, m)
    return [best[1], ('major', 'minor')[best[2]]]


# ---------- soạn: trả bars = [{len, rh:[(tick, dài, [cao độ])], lh, harm}]
def bars_of(g):
    n = len(g.b); st = [i for i in range(n) if g.pos[i] == 0]; o = []
    if not st: return [(0, g.m)]
    if st[0] > 0: o.append((st[0] - g.m, g.m))
    for a, z in zip(st, st[1:] + [None]): o.append((a, (z - a) if z else g.m))
    return [(a, l if 1 <= l <= g.m else g.m) for a, l in o]


def clean_melody(c, g, comp, level):
    M = [list(x) for x in c['melody']]
    if c['kind'] == 'vocal':  # chỗ không hát: lấy bè nhạc cụ nổi nhất
        S = [n for n in c['inst'] if n[2] >= 58]; edge = [0] + [t for m in M for t in m[:2]] + [c['dur']]
        for a, z in zip(edge[::2], edge[1::2]):
            if z - a > g.iv * g.m * .9: M += top_line([n for n in S if n[0] >= a + .1 and n[0] < z - .15])
        M.sort()
    if c['kind'] == 'piano': M = top_line([n for n in c['inst'] if n[2] >= 55])
    if not M: return []
    if c['kind'] == 'sheet': K = [[round(g.beat(m[0]) * 12), round(g.beat(m[1]) * 12), m[2]] for m in M]; return [(a, max(1, min([z] + [x[0] for x in K[i + 1:i + 2]]) - a), p) for i, (a, z, p) in enumerate(K)]
    T = quant([g.beat(m[0]) for m in M], comp, level); O = []
    for i, m in enumerate(M):
        a = T[i]; z = g.beat(m[1]) * 12; nx = T[i + 1] if i + 1 < len(M) else a + 48
        if O and O[-1][0] == a:
            if m[1] - m[0] > .8 * O[-1][3]: O[-1] = [a, 0, m[2], m[1] - m[0], z]
            continue
        O.append([a, 0, m[2], m[1] - m[0], z])
    for i, n in enumerate(O):
        nx = O[i + 1][0] if i + 1 < len(O) else n[0] + 24; gap = nx - n[4]; u = 4 if comp else 6
        e = nx if gap < (24 if level == 'de' else 12) else math.ceil(n[4] / u) * u; n[1] = max(min(e, nx) - n[0], 1)
        if n[1] < (nx - n[0]) and n[1] < u: n[1] = min(u, nx - n[0])
    if level == 'de':  # bỏ nốt lướt, giữ nốt đầu phách và nốt dài
        K = []
        for n in O:
            if K and n[0] % 12 and n[3] < .16 and n[2] != K[-1][2]: K[-1][1] = n[0] + n[1] - K[-1][0] if n[0] - K[-1][0] - K[-1][1] == 0 else K[-1][1]; continue
            K.append(n)
        O = K
    return [(n[0], n[1], n[2]) for n in O]


def top_line(N):
    o = []
    for n in sorted(N, key=lambda n: (n[0], -n[2])):
        if o and n[0] - o[-1][0] < .06: continue
        if o and n[0] < o[-1][1] - .08 and n[2] < o[-1][2] - 2: continue
        if o and n[0] < o[-1][1]: o[-1][1] = n[0]
        o.append(list(n))
    return [n for n in o if n[1] - n[0] > .05]


def arrange(c, g, level, style):
    comp = c['comp'] if 'comp' in c else is_comp([g.beat(m[0]) for m in (c['melody'] if len(c['melody']) > 24 else c['inst'])]) and g.m in (2, 3, 4); M = clean_melody(c, g, comp, level); key = c['key'][:2]; tr = 0
    if level == 'de':  # đổi về giọng ít dấu hoá nhất ở gần
        acc = lambda t: abs(speller((key[0] + t) % 12, key[1])[0])
        if acc(0) > 2: tr = min(range(-5, 7), key=lambda t: (acc(t) > 1, abs(t), acc(t)))
    if M:
        ps = np.array([p for *_, p in M]); med = float(np.median(ps)); up = 12 * round((71 - med) / 12); hi = [p + up for p in ps]; up -= 12 * (np.percentile(hi, 95) > 85)
        lim = 54 if c['kind'] == 'sheet' else 60; M = [(a, d, int(p + up + tr) + (12 if p + up + tr < lim - 2 else 0) - (12 if p + up + tr > 88 else 0)) for a, d, p in M]
    ch = list(g.ch)
    for i, x in enumerate(ch):
        if x is None and i and ch[i - 1] and any(ch[i:i + g.m]): ch[i] = ch[i - 1]
    ch = [x and [(x[0] + tr) % 12, x[1]] for x in ch]; simp = {'maj7': '', 'm7': 'm', '7': '', 'sus4': ''} if level == 'de' else {}; ch = [x and [x[0], simp.get(x[1], x[1])] for x in ch]
    B = []
    for a, l in bars_of(g):
        A, Z = a * 12, (a + l) * 12; rh = [(max(s, A) - A, min(s + d, Z) - max(s, A), [p], s < A, s + d > Z) for s, d, p in M if s < Z and s + d > A]; cs = [ch[a + i] if 0 <= a + i < len(ch) else None for i in range(l)]; segs = []
        if level == 'de' and l == 4: cs = [cs[0], cs[0], cs[2], cs[2]]
        for i, x in enumerate(cs):
            if segs and segs[-1][2] == x: segs[-1][1] += 1
            else: segs.append([i, 1, x])
        lh = []
        for i, n, x in segs:
            if x is None: continue
            r0 = 36 + x[0] if x[0] >= 5 else 48 + x[0]; S = shape(x, r0)
            for t, d, ks in lh_pattern(level, style, n, comp, g.bpm, l):
                t += i * 12; lo = min([q for u, e, ps, *_ in rh for q in ps if u < t + d and t < u + e], default=99); ps = sorted({S[k] for k in ks} if ks[0] != 'L' or S['L'] >= 26 else {S.get(k) for k in ks.replace('L', 'R')}); full = ps; ps = [q for q in ps if q < lo - 1]
                if ps: lh.append((t, d, ps, False, False))
                else:  # giai điệu xuống thấp: thay bằng bậc hợp âm cao nhất còn dưới giai điệu
                    q = max([v for k_, v in S.items() if 33 <= v < lo - 1 and k_ in 'RtfvoL'], default=None)
                    if q: lh.append((t, d, [q], False, False))
        if level == 'kho':  # thêm bè dưới giai điệu ở phách mạnh
            r2 = []
            for t, d, ps, h, z in rh:
                x = cs[min(l - 1, t // 12)]; ltop = max([q for u, e, qs, *_ in lh for q in qs if u < t + d and t < u + e], default=0)
                if x and not h and not z and t % 24 == 0 and d >= 6:
                    pc = {(x[0] + v) % 12 for v in QUAL[x[1]]}; p = ps[0]
                    if p % 12 in pc or d >= 12:
                        for q in range(p - 3, max(ltop + 1, p - 10), -1):
                            if q % 12 in pc and ps[0] - q > 2 and len(ps) < (3 if t == 0 else 2): ps = [q] + ps
                r2.append((t, d, ps, h, z))
            rh = r2
        B.append(dict(len=l * 12, rh=rh, lh=lh, harm=[(i * 12, x) for i, n, x in segs if x], beat=a))
    return B, comp, [(key[0] + tr) % 12, key[1]], tr


def literal(c, g):
    """Chép sát bản đàn: gom nốt cùng lúc, chia hai tay theo tầm với, mỗi tay một bè."""
    N = [n for n in c['inst'] if n[3] > 12]; ons = [g.beat(n[0]) for n in N]; sh = c['kind'] == 'sheet'; comp = c['comp'] if sh else is_comp(ons) and g.m in (2, 3, 4); T = [round(o * 12) for o in ons] if sh else quant(ons, comp, 'goc'); slot = {}; hand = {(t, n[2]): n[4] for n, t in zip(N, T)} if sh else None
    for n, t in zip(N, T): slot.setdefault(t, {}); q = slot[t]; q[n[2]] = max(q.get(n[2], 0), g.beat(n[1]) * 12 - t)
    L, R = 48., 72.; H = [[], []]; ts = sorted(slot)
    for t in ts:
        ps = sorted(slot[t]); best = None
        for k in range(len(ps) + 1):
            a, b = ps[:k], ps[k:]; e = 0
            for h, m, lo in ((a, L, 1), (b, R, 0)):
                if h: e += abs(np.mean(h) - m) * .6 + max(0, h[-1] - h[0] - 12) * 4 + max(0, len(h) - 5) * 6
            e += sum(max(0, p - 64) for p in a) * .8 + sum(max(0, 55 - p) for p in b) * .8
            if best is None or e < best[0]: best = (e, a, b)
        _, a, b = best
        if hand: a, b = [[p for p in ps if hand[t, p] == k] for k in (1, 0)]  # sheet đọc từ ảnh đã biết tay nào
        if a: L = .6 * L + .4 * np.mean(a); H[1].append((t, a))
        if b: R = .6 * R + .4 * np.mean(b); H[0].append((t, b))
    ev = [[], []]
    for h in (0, 1):
        for i, (t, ps) in enumerate(H[h]):
            nx = H[h][i + 1][0] if i + 1 < len(H[h]) else t + 24; d = max(slot[t][p] for p in ps); u = 4 if comp else 6; e = min(nx, t + round(d)) if sh else nx if nx - t - d < 12 else min(nx, t + max(u, math.ceil(d / u) * u)); ev[h].append((t, e - t, ps))
    ch = list(g.ch); B = []
    for a, l in bars_of(g):
        A, Z = a * 12, (a + l) * 12; f = lambda E: [(max(s, A) - A, min(s + d, Z) - max(s, A), list(ps), s < A, s + d > Z) for s, d, ps in E if s < Z and s + d > A]; harm = []
        for i in range(l):
            x = ch[a + i] if 0 <= a + i < len(ch) else None
            if x and (not harm or harm[-1][1] != x): harm.append((i * 12, x))
        B.append(dict(len=l * 12, rh=f(ev[0]), lh=f(ev[1]), harm=[] if c.get('guess') else harm, beat=a))
    return B, comp, c['key'][:2], 0


def trim(B):
    k = [i for i, b in enumerate(B) if b['rh'] or b['lh']]; return B[k[0]:k[-1] + 1] if k else []


# ---------- khắc nhạc: MEI → Verovio → SVG → PDF
def mei(B, comp, key, bpm, meter, giang=4):
    k, sp = speller(*key, giang); ids = {}; X = []; nid = [0]; full = meter * 12; ts = lambda l: (l // 4, 8) if comp else (l // 12, 4); prev = full; pend = [[], []]; last = None
    sig = lambda n: {'F C G D A E B'.split()[i].lower(): 1 for i in range(max(0, n))} | {'B E A D G C F'.split()[i].lower(): -1 for i in range(max(0, -n))}
    for bi, b in enumerate(B):
        body = []; ties = []; ex = []
        if b['len'] != prev: c, u = ts(b['len']); X.append(f'<scoreDef><staffGrp><staffDef n="1" lines="5"><meterSig count="{c}" unit="{u}"/></staffDef><staffDef n="2" lines="5"><meterSig count="{c}" unit="{u}"/></staffDef></staffGrp></scoreDef>'); prev = b['len']
        for h, ev in enumerate((b['rh'], b['lh'])):
            state = {}; base = sig(k); trip = set()
            if not comp:
                for t, d, *_ in ev:
                    for q in (t, t + d):
                        if q % 3: trip.add(q // 12)
            seq = []; at = 0
            for t, d, ps, hold, cont in ev:
                if t > at: seq += [(x, None, 0, 0) for x in spell(comp, at, t, b['len'], trip)]
                t = max(t, at); d2 = max(0, min(b['len'], t + d) - t) if t + d > at else 0; xs = spell(comp, t, t + d2, b['len'], trip); seq += [(x, ps, hold or i > 0, cont or i < len(xs) - 1) for i, x in enumerate(xs)]; at = max(at, t + d2)
            if at < b['len']: seq += [(x, None, 0, 0) for x in spell(comp, at, b['len'], b['len'], trip)]
            if not ev: body.append(f'<staff n="{h + 1}"><layer n="1"><mRest/></layer></staff>'); pend[h] = []; continue
            out = []; grp = None; tup = None; prevn = pend[h]; pend[h] = []
            def close():
                nonlocal grp
                if grp:
                    s, items, nn = grp; (tup[1] if tup else out).append(f'<beam>{"".join(items)}</beam>' if nn > 1 else ''.join(items)); grp = None
            def ctup():
                nonlocal tup
                close()
                if tup: out.append(f'<tuplet num="3" numbase="2" num.format="count" bracket.visible="{"false" if tup[2] else "true"}">{"".join(tup[1])}</tuplet>'); tup = None
            for (a, n, dur, dot, tr), ps, hold, cont in seq:
                bt = a // 12; g_ = bt if comp or bt in trip or b['len'] == 36 and dur == '16' else a // (24 if b['len'] != 36 and not {bt, bt ^ 1} & trip else 12)
                if tup and tup[0] != bt: ctup()
                if tr and not tup: close(); tup = [bt, [], True]
                if tr and (dur == '4' or ps is None): tup[2] = False
                at_ = f'dur="{dur}"' + (' dots="1"' if dot else '')
                if ps is None: close(); (tup[1] if tup else out).append(f'<rest {at_}/>'); prevn = []; continue
                ns = []; cur = []
                for p in ps:
                    nm, ac, oc = sp(p); nid[0] += 1; i = f'n{nid[0]}'; was = state.get((nm, oc), base.get(nm, 0)); s_ = f'<note xml:id="{i}" pname="{nm}" oct="{oc}"'; s_ += '' if len(ps) > 1 else ' ' + at_; q = {-2: 'ff', -1: 'f', 0: 'n', 1: 's', 2: 'x'}[ac]
                    tied = hold and any(pp == p for pp, _ in prevn); s_ += f' accid="{q}"' if was != ac and not tied else f' accid.ges="{q}"' if ac else ''
                    if not tied: state[(nm, oc)] = ac
                    ns.append(s_ + '/>'); cur.append((p, i)); ids[i] = dict(m=bi, t=a, d=n, p=p, s=h, h=1 if tied else 0)
                    if tied: j = next(j for pp, j in prevn if pp == p); ties.append(f'<tie startid="#{j}" endid="#{i}"/>'); ids[j]['nx'] = i
                x = ns[0] if len(ps) == 1 else f'<chord {at_}>{"".join(ns)}</chord>'; prevn = cur if cont else []
                if dur in ('8', '16'):
                    if grp and grp[0] != (g_, h): close()
                    if not grp: grp = [(g_, h), [], 0]
                    grp[1].append(x); grp[2] += 1
                else: close(); (tup[1] if tup else out).append(x)
            ctup(); pend[h] = prevn; body.append(f'<staff n="{h + 1}"><layer n="1">{"".join(out)}</layer></staff>')
        for t, x in b['harm']:
            nm, ac, _ = sp(60 + x[0]); q = nm.upper() + {-1: '♭', 1: '♯', 0: '', 2: '♯♯', -2: '♭♭'}[ac] + x[1]
            if q != last: ex.append(f'<harm staff="1" place="above" tstamp="{t / 12 * (1.5 if False else 1) * (3 if comp else 1) + 1 if comp else t / 12 + 1}">{q}</harm>')
            last = q
        if bi == 0: ex.append(f'<tempo staff="1" place="above" tstamp="1" midi.bpm="{round(bpm * (1.5 if comp else 1))}"><rend glyph.auth="smufl" fontstyle="normal">{"&#xECA5;" + (" &#xECB7;" if comp else "")}</rend> = {round(bpm)}</tempo>')
        X.append(f'<measure xml:id="m{bi}" n="{bi + 1}"{" right=" + chr(34) + "end" + chr(34) if bi == len(B) - 1 else ""}>{"".join(body)}{"".join(ex)}{"".join(ties)}</measure>')
    c, u = ts(full); ks = f'{abs(k)}{"s" if k > 0 else "f"}' if k else '0'
    return f'''<?xml version="1.0"?><mei xmlns="http://www.music-encoding.org/ns/mei" meiversion="5.0"><meiHead><fileDesc><titleStmt><title/></titleStmt><pubStmt/></fileDesc></meiHead><music><body><mdiv><score><scoreDef keysig="{ks}" meter.count="{c}" meter.unit="{u}"><staffGrp symbol="brace" bar.thru="true"><staffDef n="1" lines="5" clef.shape="G" clef.line="2"/><staffDef n="2" lines="5" clef.shape="F" clef.line="4"/></staffGrp></scoreDef><section>{"".join(X)}</section></score></mdiv></body></music></mei>''', ids


def engrave(B, comp, key, bpm, meter, out, title, sub, giang=4):
    import verovio, pymupdf, xml.etree.ElementTree as ET
    from PIL import Image
    src, ids = mei(B, comp, key, bpm, meter, giang); open(out + '/score.mei', 'w', encoding='utf-8').write(src); tk = verovio.toolkit()
    tk.setOptions(dict(pageWidth=2100, pageHeight=2970, pageMarginTop=230, pageMarginBottom=90, pageMarginLeft=90, pageMarginRight=90, scale=42, font='Bravura', header='none', footer='none', breaks='auto', adjustPageHeight=False, justifyVertically=False, spacingSystem=9, spacingStaff=9, spacingLinear=.29, spacingNonLinear=.58, mnumInterval=0, harmDist=1.4, svgHtml5=False, unit=9, condense='none', svgAdditionalAttribute=['staff@n']))
    if not tk.loadData(src): raise SystemExit(L('Không khắc được sheet', 'Could not engrave the sheet'))
    tk.renderToMIDIFile(out + '/score.mid')
    W, H = 595.28, 841.89; doc = pymupdf.open(); Ms, Ns = [None] * len(B), []; sysn = 0; pages = []; fnt = FONTS + '/DejaVuSans.ttf'; bold = FONTS + '/DejaVuSans-Bold.ttf'
    num = lambda s: [float(v) for v in re.findall(r'-?\d+\.?\d*(?:e-?\d+)?', s)]; tag = lambda e: e.tag.split('}')[-1]
    for pi in range(1, tk.getPageCount() + 1):
        svg = tk.renderToSVG(pi); root = ET.fromstring(svg); inner = next(e for e in root.iter() if tag(e) == 'svg' and 'definition-scale' in e.get('class', '')); vb = num(inner.get('viewBox')); mg = next(e for e in inner.iter() if tag(e) == 'g' and 'page-margin' in e.get('class', '')); ox, oy = num(mg.get('transform')); k = W / vb[2]; X = lambda x: (x + ox) * k; Y = lambda y: (y + oy) * k
        for s in mg.iter():
            if tag(s) != 'g' or 'system' not in s.get('class', '').split(): continue
            for m in s.iter():
                if tag(m) != 'g' or 'measure' not in m.get('class', '').split(): continue
                i = int(m.get('id')[1:]); xs, ys = [], []
                for st in m:
                    if tag(st) == 'g' and 'staff' in st.get('class', '').split():
                        for p in st:
                            if tag(p) == 'path': v = num(p.get('d')); xs += v[::2]; ys += v[1::2]
                Ms[i] = dict(page=pi - 1, sys=sysn, x0=X(min(xs)), x1=X(max(xs)), y0=Y(min(ys)), y1=Y(max(ys)), len=B[i]['len'] / (8 if comp else 12), ok=True, rs=0, re=0, volta=None)
                for n in m.iter():
                    if tag(n) == 'g' and 'note' in n.get('class', '').split() and n.get('id') in ids:
                        hd = next((u for q in n.iter() if tag(q) == 'g' and 'notehead' in q.get('class', '') for u in q.iter() if tag(u) == 'use'), None); v = num(hd.get('transform') or f"{hd.get('x')} {hd.get('y')}"); ids[n.get('id')].update(pg=pi - 1, x=X(v[0]) + 3.1, y=Y(v[1]))
            sysn += 1
        fs, txt = flat(root, inner, mg); d = pymupdf.open('svg', fs.encode()); doc.insert_pdf(pymupdf.open('pdf', d.convert_to_pdf())); pages.append([(X(x), Y(y), z * k, re.sub(r'\s+', ' ', re.sub(r'\s*([\uea64\uea65\uea66])\s*', lambda q: '♭♮♯'[ord(q[1]) - 0xea64], t).replace('\ueca5', '♩').replace('\uecb7', '.')).strip()) for x, y, z, t in txt])
    for p, L in zip(doc, pages):
        for x, y, z, t in L: p.insert_text((x, y), t.replace(' .', '.'), fontsize=10.5, fontname='tn', fontfile=fnt)
    p0 = doc[0]; f = pymupdf.Font(fontfile=bold); z = min(20, 20 * 500 / max(1, f.text_length(title, 20))); p0.insert_text(((W - f.text_length(title, z)) / 2, 40), title, fontsize=z, fontname='tb', fontfile=bold); f2 = pymupdf.Font(fontfile=fnt); p0.insert_text(((W - f2.text_length(sub, 9.5)) / 2, 55), sub, fontsize=9.5, fontname='tn', fontfile=fnt, color=(.35, .38, .45))
    doc.subset_fonts(); doc.save(out + '/source.pdf', garbage=3, deflate=True); q = 8 if comp else 12
    for i, n in ids.items():
        if 'x' not in n: continue
        d, j = n['d'], n
        while 'nx' in j: j = ids[j['nx']]; d += j['d']
        Ns.append(dict(m=n['m'], t=round(n['t'] / q, 4), d=round(d / q, 4), p=n['p'], s=n['s'], n=2, pg=n['pg'], x=round(n['x'], 2), y=round(n['y'], 2), h=n['h'], g=0))
    P = []
    for i, p in enumerate(doc):
        M_ = [m for m in Ms if m['page'] == i]; y0 = 18 if i == 0 else min(m['y0'] for m in M_) - 44; y1 = min(H, max(m['y1'] for m in M_) + 44); c = pymupdf.Rect(3, max(0, y0), W - 3, y1); zz = 2200 / c.width; px = p.get_pixmap(matrix=pymupdf.Matrix(zz, zz), clip=c, colorspace=pymupdf.csGRAY, alpha=False); im = Image.frombytes('L', (px.width, px.height), px.samples); im.save(f'{out}/p{i}.webp', quality=82, method=5); P.append(dict(x=c.x0, y=c.y0, w=c.width, h=c.height))
        if i == 0: a, b = M_[0]['y0'] - 26, M_[0]['y1'] + 14; t = im.crop((0, int((a - c.y0) * zz), im.width, int((b - c.y0) * zz))); t.thumbnail((1100, 600)); t.save(out + '/thumb.webp', quality=80)
    for m in Ms:
        for a in ('x0', 'x1', 'y0', 'y1'): m[a] = round(m[a], 2)
    return P, Ms, Ns


def flat(root, inner, mg):
    """SVG của Verovio có <svg> lồng và style CSS, MuPDF không vẽ được: trải phẳng, ghi nét vẽ thẳng vào từng thẻ. Chữ để vẽ riêng."""
    import xml.etree.ElementTree as ET
    tag = lambda e: e.tag.split('}')[-1]; vb = inner.get('viewBox'); D = next(e for e in root.iter() if tag(e) == 'defs'); G = {p.get('id'): p.get('d') for p in D if tag(p) == 'path'}; o = []; T = []
    def walk(e, hide=False):
        t, c = tag(e), e.get('class', '')
        if t == 'text':
            z = next((float(re.sub('[a-z]', '', q.get('font-size'))) for q in e.iter() if tag(q) == 'tspan' and q.get('font-size')), 405); q = next((q for q in e.iter() if q.get('x')), None); q is not None and ''.join(e.itertext()).strip() and T.append((float(q.get('x')), float(q.get('y')), z, ''.join(e.itertext()))); return
        if 'placeholder' in c or 'bounding-box' in c: return
        if t == 'use': o.append(f'<path transform="{e.get("transform")} scale(1,-1)" d="{G[e.get("{http://www.w3.org/1999/xlink}href")[1:]]}" fill="black"/>'); return
        if t == 'path': sw = e.get('stroke-width'); fl = 'black' if 'Z' in e.get('d').upper() or (e.get('fill') or '') not in ('', 'none') or any('tie' in q or 'slur' in q for q in hold) else 'black' if 'grpSym' in hold else 'none'; o.append(f'<path d="{e.get("d")}" fill="{fl}" stroke="black" stroke-width="{sw or 0}"' + (' stroke-linecap="round" stroke-linejoin="round"' if e.get('stroke-linecap') else '') + '/>'); return
        if t in ('polygon', 'ellipse', 'rect'): o.append('<' + t + ' ' + ' '.join(f'{k}="{v}"' for k, v in e.attrib.items() if k in ('points', 'cx', 'cy', 'rx', 'ry', 'x', 'y', 'width', 'height')) + ' fill="black"/>'); return
        hold.append(c)
        for q in e: walk(q)
        hold.pop()
    hold = []
    for q in mg: walk(q)
    w, h = vb.split()[2:]
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="595.28" height="841.89" viewBox="0 0 {w} {h}"><g transform="{mg.get("transform")}">{"".join(o)}</g></svg>', T


def check(B, level):
    """Luật cứng: đủ phách, hai tay không giẫm nhau, tầm với."""
    bad = []
    for i, b in enumerate(B):
        for h in ('rh', 'lh'):
            at = 0
            for t, d, ps, *_ in b[h]:
                if t < at or t + d > b['len'] or d <= 0: bad.append((i, h, 'chồng phách', t, d))
                if level != 'goc' and max(ps) - min(ps) > (7 if level == 'de' else 16): bad.append((i, h, 'quá tầm', ps))
                at = t + d
        for t, d, ps, *_ in b['rh']:
            for u, e, qs, *_ in b['lh']:
                if level != 'goc' and u < t + d and t < u + e and max(qs) >= min(ps): bad.append((i, 'giẫm tay', ps, qs))
    return bad


def main(core, out, level, style, title, tempo=None):
    c = json.load(open(core)); c['fix'] = {**(c.get('fix') or {}), **({'mul': tempo} if tempo else {})}; c['key'] = c['key'] if c['kind'] == 'sheet' else best_key(c); os.makedirs(out, exist_ok=True); g = Grid(c, c.get('fix')); r = literal(c, g) if level == 'goc' else arrange(c, g, level, style); B, comp, key, tr = r; B = trim(B)
    if len(B) < 2: raise SystemExit(L('Không nghe ra giai điệu trong file này', 'No melody found in this file'))
    bad = check(B, level); bad and print('luật', len(bad), bad[:4], file=sys.stderr)
    k, sp = speller(*key); nm = sp(60 + key[0]); K = nm[0].upper() + {-1: '♭', 1: '♯', 0: ''}[nm[1]] + ('m' if key[1] == 'minor' else ''); sub = (L('Bản hai tay', 'Two hands') if c['kind'] == 'sheet' and level == 'goc' else L(*LV[level])) + ('' if level == 'goc' else ', ' + ST[style]) + L(', giọng ', ', key of ') + K + (L(' (đã đổi giọng cho dễ đánh)', ' (transposed to an easier key)') if tr else ''); P, M, N = engrave(B, comp, key, g.bpm, g.m, out, title, sub, c.get('giang', 4))
    for m, b in zip(M, B): m['sec'] = [round(g.sec(b['beat'] + i), 3) for i in range(b['len'] // 12 + 1)]
    conf = [c['conf'][i] for i in range(len(c['conf']))]; bpm = round(g.bpm * (1.5 if comp else 1), 1)
    json.dump(dict(pages=P, measures=M, notes=N, order=list(range(len(M))), bpm=bpm, quality=1, jumps=[], staves=2, comp=comp), open(out + '/score.json', 'w'), separators=(',', ':'))
    return dict(pages=len(P), measures=len(M), quality=1, bpm=bpm, playable=len(N) > 8, key=K, tr=tr, beats=g.m, mul=g.mul, comp=comp, rules=len(bad))

