"""Bước 1, nghe: file nhạc → core.json (nhịp, giai điệu, hợp âm, giọng).
Tiến độ in ra stderr từng dòng: "@<phần trăm> <việc đang làm>"."""
import sys, os, shutil, json, subprocess, warnings; warnings.filterwarnings('ignore')
os.environ.setdefault('HF_HUB_DISABLE_PROGRESS_BARS', '1'); os.environ.setdefault('PYTORCH_ENABLE_MPS_FALLBACK', '1')
import numpy as np, torch, librosa
from .lang import L
DEV = os.environ.get('AUDIO_TO_SHEET_DEVICE') or ('cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu')
say = lambda p, s: print(f'@{p} {s}', file=sys.stderr, flush=True)
free = lambda: torch.mps.empty_cache() if DEV == 'mps' else None


def load(path):
    if not shutil.which('ffmpeg'): raise SystemExit(L('Chưa cài ffmpeg', 'ffmpeg is not installed'))
    if not os.path.isfile(path): raise SystemExit(L('Không thấy file: ', 'File not found: ') + path)
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vn', '-ac', '2', '-ar', '44100', '-f', 'f32le', '-'], capture_output=True)
    x = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).T
    if x.shape[1] < 44100 * 8: raise SystemExit(L('File hỏng hoặc ngắn hơn 8 giây', 'The file is damaged or shorter than 8 seconds'))
    if x.shape[1] > 44100 * 720: raise SystemExit(L('Bài dài quá 12 phút', 'The file is longer than 12 minutes'))
    if np.sqrt((x ** 2).mean()) < 1e-4: raise SystemExit(L('File không có tiếng', 'The file is silent'))
    return x.copy()


def stems(x):
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    m = get_model('htdemucs'); w = torch.from_numpy(x); r = w.mean(0); s = r.std() + 1e-8
    with torch.no_grad(): o = apply_model(m, ((w - r.mean()) / s)[None], device=DEV, shifts=1, overlap=.25)[0] * s
    o = {k: v.cpu().numpy() for k, v in zip(m.sources, o)}; del m; free(); return o


def beats(x):
    from beat_this.inference import Audio2Beats
    b, d = Audio2Beats('final0', device=DEV)(x.mean(0), 44100); free(); return np.array(b), np.array(d)


_det = None
def notes_of(y):  # mono 44.1k → [(bắt đầu, kết thúc, cao độ, lực)]
    global _det
    if _det is None:
        import dettato; _det = dettato.Dettato.from_pretrained(DEV)
    g = _det.pitched(librosa.resample(y, orig_sr=44100, target_sr=16000).astype(np.float32))[3]; free()
    return sorted((float(n[0]), float(n[1]), int(round(n[2])), float(n[3]) if len(n) > 3 else 80.) for t in g for n in t['notes'])


def piano_notes(x):
    import torch.jit
    if not hasattr(torch.jit, 'script'): import importlib; torch.jit.script = importlib.import_module('torch.jit._script').script  # torch mới giấu hàm này
    import transkun, moduleconf, soxr
    d = os.path.dirname(transkun.__file__) + '/pretrained/2.0'
    c = moduleconf.parseFromFile(d + '.conf')['Model']; k = torch.load(d + '.pt', map_location='cpu', weights_only=False)
    m = c.module.TransKun(conf=c.config); m.load_state_dict(k.get('best_state_dict', k.get('state_dict')), strict=False); m.eval()
    with torch.no_grad(): E = m.transcribe(torch.from_numpy(soxr.resample(x.T, 44100, m.fs).astype(np.float32)), discardSecondHalf=False)
    return sorted((float(n.start), float(n.end), int(n.pitch), float(n.velocity)) for n in E if n.pitch > 0)


def rms(y, hop=4410): n = len(y) // hop; return np.sqrt((y[:n * hop].reshape(n, hop) ** 2).mean(1))


def split_repeats(N, y):
    """Bộ dò nốt hay gộp hai nốt hát liền cùng cao độ: tách ở chỗ giọng hụt rồi vào lại."""
    hop = 441; e = librosa.feature.rms(y=y, frame_length=1764, hop_length=hop)[0]; e = np.convolve(e, np.hanning(7) / np.hanning(7).sum(), 'same'); out = []
    for a, b, p, v in N:
        cuts = []; i, j = int(a * 100), min(len(e), int(b * 100)); s = e[i:j]
        if len(s) > 26:
            for k in range(10, len(s) - 10):
                if s[k] == s[max(0, k - 6):k + 7].min() and s[k] < .5 * min(s[max(0, k - 16):k].max(), s[k:k + 17].max()) and (not cuts or k - cuts[-1] > 12): cuts.append(k)
        q = [a] + [a + k / 100 for k in cuts] + [b]; out += [(q[k], q[k + 1], p, v) for k in range(len(q) - 1)]
    return out


def mono(N, vocal=True):
    """Giữ một bè: chỗ chồng nhau chọn nốt dài và to, gần âm khu của bài."""
    if not N: return []
    N = [n for n in N if n[1] - n[0] >= .06]; med = np.median([n[2] for n in N]) if N else 60; w = lambda n: min(n[1] - n[0], .8) * (n[3] / 80) * (1 - min(.8, max(0, abs(n[2] - med) - 7) * .07)) * (1 if vocal else 1 + (n[2] - med) * .06)
    out = []
    for n in sorted(N, key=w, reverse=True):
        a, b = n[0], n[1]
        for m in out:
            if min(b, m[1]) - max(a, m[0]) > .4 * min(b - a, m[1] - m[0]): break
        else: out.append(n)
    out.sort(); r = []
    for i, n in enumerate(out):
        e = min(n[1], out[i + 1][0]) if i + 1 < len(out) else n[1]
        if e - n[0] >= .05: r.append([n[0], e, n[2], n[3]])
    for i, n in enumerate(r):  # nhảy quãng 8 lạc
        near = [m[2] for m in r[max(0, i - 3):i + 4] if m is not n]
        if len(near) >= 4:
            c = np.median(near)
            for k in (12, -12):
                if abs(n[2] - c) >= 10 and abs(n[2] + k - c) <= 4: n[2] += k; break
    return r


def grid(b, d, x):
    """Xếp phách thành ô nhịp: vị trí phách trong ô bằng quy hoạch động, chỉ lệch khi thật chắc."""
    if len(b) < 8: raise SystemExit(L('Không bắt được nhịp của bài này', 'Could not find a beat in this file'))
    iv = np.median(np.diff(b)); full = [b[0]]
    for t in b[1:]:  # vá phách bị hụt
        k = int(round((t - full[-1]) / iv)); g = full[-1]
        if k > 1 and k < 9: full += [g + (t - g) * j / k for j in range(1, k)]
        full.append(t)
    b = np.array(full); isd = np.array([np.min(np.abs(d - t)) < .07 if len(d) else False for t in b]); idx = np.flatnonzero(isd); gaps = np.diff(idx)
    meter = 3 if len(gaps) and (gaps == 3).sum() > (gaps == 4).sum() + (gaps == 2).sum() and (gaps == 3).sum() > .4 * len(gaps) else 4
    C = np.zeros((len(b), meter)); B = np.zeros((len(b), meter), int)
    em = lambda i, s: (2. if s == 0 else -2.) if isd[i] else (-.6 if s == 0 else .1)
    for s in range(meter): C[0, s] = em(0, s)
    for i in range(1, len(b)):
        for s in range(meter):
            q = [C[i - 1, r] - (0 if (r + 1) % meter == s else 9) for r in range(meter)]; k = int(np.argmax(q)); C[i, s] = q[k] + em(i, s); B[i, s] = k
    s = int(np.argmax(C[-1])); P = [s]
    for i in range(len(b) - 1, 0, -1): s = B[i, s]; P.append(s)
    return b, P[::-1], meter


MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]); MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.6, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
QUAL = {'': (0, 4, 7), 'm': (0, 3, 7), '7': (0, 4, 7, 10), 'maj7': (0, 4, 7, 11), 'm7': (0, 3, 7, 10), 'sus4': (0, 5, 7), 'dim': (0, 3, 6)}
PRI = {'': 0, 'm': 0, '7': -.035, 'maj7': -.045, 'm7': -.04, 'sus4': -.06, 'dim': -.05}


def key_of(c):
    z = lambda v: (v - v.mean()) / (v.std() + 1e-9); return max(((float(z(c) @ z(np.roll(m, k))), k, q) for k in range(12) for m, q in ((MAJ, 'major'), (MIN, 'minor'))))


def chords(har, bass, b, pos):
    """Hợp âm theo từng phách: chroma phần đệm + nốt bass, làm mượt bằng Viterbi, thích đổi ở đầu ô."""
    hop = 2048; sr = 22050; f = lambda y, lo, n: librosa.feature.chroma_cqt(y=librosa.resample(y, orig_sr=44100, target_sr=sr), sr=sr, hop_length=hop, fmin=librosa.note_to_hz(lo), n_octaves=n, norm=None)
    H, L = f(har, 'C3', 4), f(bass, 'C1', 3); T = librosa.times_like(H, sr=sr, hop_length=hop); e = np.append(b, 2 * b[-1] - b[-2]); O = []; hs, bs = [], []
    for i in range(len(b)):
        s = (T >= e[i]) & (T < e[i + 1]); s = s if s.any() else np.abs(T - b[i]) < .1; h, l = H[:, s].mean(1), L[:, s].mean(1); hs.append(h); bs.append(l)
    hs, bs = np.array(hs), np.array(bs); tot = hs.sum(1); k = key_of((hs / (tot[:, None] + 1e-9)).sum(0)); dia = {(k[1] + v) % 12 for v in ((0, 2, 4, 5, 7, 9, 11) if k[2] == 'major' else (0, 2, 3, 5, 7, 8, 10, 11))}
    names = [(r, q) for q in QUAL for r in range(12)]; X = np.zeros((len(names), 12))
    for i, (r, q) in enumerate(names):
        for j, v in enumerate(QUAL[q]): X[i, (r + v) % 12] = (1, .85, .8, .55)[j]
        X[i] /= np.linalg.norm(X[i])
    pr = np.array([PRI[q] + .03 * (np.mean([(r + v) % 12 in dia for v in QUAL[q]]) - 1) for r, q in names]); hn = hs / (np.linalg.norm(hs, axis=1, keepdims=True) + 1e-9); bn = bs / (np.linalg.norm(bs, axis=1, keepdims=True) + 1e-9)
    E = hn @ X.T + .22 * bn[:, [r for r, _ in names]] + pr; quiet = tot < .03 * np.percentile(tot, 90); E[quiet] = 0
    C = E[0].copy(); B = []
    for i in range(1, len(b)):
        pen = .28 if pos[i] == 0 else .42 if pos[i] == 2 else .75; j = int(np.argmax(C)); st = C[j] - pen > C; B.append(np.where(st, j, np.arange(len(C)))); C = np.where(st, C[j] - pen, C) + E[i]
    j = int(np.argmax(C)); P = [j]
    for bb in reversed(B): j = int(bb[j]); P.append(j)
    P = P[::-1]; conf = [float(E[i, P[i]]) for i in range(len(b))]
    return [None if quiet[i] else [names[P[i]][0], names[P[i]][1]] for i in range(len(b))], [round(c, 2) for c in conf], k


def main(path, out):
    os.makedirs(out, exist_ok=True); say(2, L('Đang mở file', 'Opening the file')); x = load(path); say(8, L('Đang tách giọng hát và nhạc cụ', 'Separating vocals and instruments')); S = stems(x)
    m = {k: v.mean(0) for k, v in S.items()}; R = {k: rms(v) for k, v in m.items()}; mix = rms(x.mean(0)); loud = np.percentile(mix, 90)
    act = float((R['vocals'] > .12 * loud).mean()); rv = float(np.sqrt((m['vocals'] ** 2).mean()) / np.sqrt((x.mean(0) ** 2).mean())); rd = float(np.sqrt((m['drums'] ** 2).mean()) / np.sqrt((x.mean(0) ** 2).mean()))
    say(35, L('Đang bắt nhịp', 'Finding the beat')); b, d = beats(x); b, pos, meter = grid(b, d, x)
    kind = 'vocal' if act > .15 and rv > .12 else 'band'; pn = []
    if kind == 'band' and rd < .12:
        say(45, L('Bài này chỉ có đàn, đang dò từng nốt piano', 'Solo piano, transcribing every note')); pn = piano_notes(x); kind = 'piano' if len(pn) > .8 * len(x[0]) / 44100 else 'band'
    har = m['other'] + (.5 * m['vocals'] if kind == 'vocal' else m['vocals'] + 0) + (.3 * m['bass']); say(60, L('Đang nghe hợp âm', 'Listening for chords')); ch, conf, k = chords(har, m['bass'] + m['other'] * .5, b, pos)
    if kind == 'piano': inst = pn; mel = []
    else: say(70, L('Đang nghe giai điệu nền', 'Listening for the backing melody')); inst = notes_of(m['other'])
    if kind == 'vocal':
        say(85, L('Đang nghe giọng hát', 'Listening to the vocals')); q = np.interp; v = notes_of(m['vocals']); lv = R['vocals']; v = [n for n in v if lv[int(n[0] * 10):int(n[1] * 10) + 1].max(initial=0) > .07 * loud]; mel = mono(split_repeats(v, m['vocals']))
    elif kind == 'band': mel = mono([n for n in inst if n[2] >= 55], False)
    r = lambda N: [[round(float(a), 3), round(float(c), 3), int(p), int(v)] for a, c, p, v in N]
    json.dump(dict(v=1, kind=kind, dur=round(x.shape[1] / 44100, 2), beats=[round(float(t), 3) for t in b], pos=[int(p) for p in pos], meter=meter, key=[int(k[1]), k[2], round(k[0], 1)], chords=ch, conf=conf, melody=r(mel), inst=r(inst), info=dict(vocal=round(rv, 3), active=round(act, 2), drums=round(rd, 3))), open(out + '/core.json', 'w'), separators=(',', ':'))
    say(95, L('Đang chép thành sheet', 'Writing the sheet'))

