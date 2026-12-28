"""Tự tổng hợp đoạn đầu "Ode to Joy" (Beethoven, đã hết bản quyền) để chạy thử: python examples/make_demo.py demo.wav"""
import sys, wave
import numpy as np
SR, BEAT = 44100, .6
TUNE = [(64, 1), (64, 1), (65, 1), (67, 1), (67, 1), (65, 1), (64, 1), (62, 1), (60, 1), (60, 1), (62, 1), (64, 1)]
TUNE = TUNE + [(64, 1.5), (62, .5), (62, 2)] + TUNE + [(62, 1.5), (60, .5), (60, 2)]
BASS = [(48, 55), (43, 55), (48, 55), (43, 53), (48, 55), (43, 55), (48, 55), (48, 52)]


def tone(p, sec, vol):
    t = np.arange(int(SR * (sec + .25))) / SR; f = 440 * 2 ** ((p - 69) / 12)
    y = sum(np.sin(2 * np.pi * f * k * t) * .55 ** (k - 1) * np.exp(-t * (1.2 + .8 * k)) for k in range(1, 9))
    return vol * y * np.minimum(1, t / .004) * np.clip((sec + .25 - t) / .2, 0, 1)


def main(path):
    N, at = [], 0.
    for p, d in TUNE: N.append((at, p, d, .5)); at += d
    for i, (a, b) in enumerate(BASS):
        for k in range(4): N.append((i * 4 + k, a if k % 2 == 0 else b, 1, .4 if k == 0 else .28))
    x = np.zeros(int(SR * (at * BEAT + 1.5)))
    for t, p, d, v in N: y = tone(p, d * BEAT, v); i = int((t * BEAT + .3) * SR); x[i:i + len(y)] += y[:len(x) - i]
    with wave.open(path, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x / abs(x).max() * 28000).astype('<i2').tobytes())


if __name__ == '__main__': main(sys.argv[1] if len(sys.argv) > 1 else 'demo.wav')
