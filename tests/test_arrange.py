"""Kiểm phần soạn và khắc bằng dữ liệu dựng sẵn, không cần tải mô hình AI."""
import json
import pymupdf, pytest
from audio_to_sheet import LEVELS, STYLES, transcribe

TUNE = [64, 64, 65, 67, 67, 65, 64, 62, 60, 60, 62, 64, 64, 62, 62, 62]


def core():
    n, iv = 32, .6; M = [[round(i * iv, 3), round((i + 1) * iv, 3), TUNE[i % 16], 80] for i in range(n)]
    B = [[round(i * iv, 3), round((i + 1) * iv, 3), 48 if i % 2 == 0 else 55, 60] for i in range(n)]
    return dict(v=1, kind='band', dur=n * iv, beats=[round(i * iv, 3) for i in range(n)], pos=[i % 4 for i in range(n)], meter=4, key=[0, 'major', 1], chords=[[0, ''] if i // 4 % 2 == 0 else [7, ''] for i in range(n)], conf=[.9] * n, melody=M, inst=sorted(M + B))


@pytest.mark.parametrize('style', STYLES)
@pytest.mark.parametrize('level', LEVELS)
def test_sheet(tmp_path, level, style):
    (tmp_path / 'core.json').write_text(json.dumps(core()))
    r = transcribe('x.mp3', str(tmp_path), level, style, 'Bài thử tiếng Việt', reuse=True)
    assert (r['measures'], r['key'], r['bpm'], r['rules']) == (8, 'C', 100, 0)
    assert 'Bài thử tiếng Việt' in pymupdf.open(tmp_path / 'source.pdf')[0].get_text()
    assert (tmp_path / 'score.mid').read_bytes()[:4] == b'MThd'
    top = {}
    for n in json.loads((tmp_path / 'score.json').read_text())['notes']:
        if n['s'] == 0 and not n['h']: top[n['m'], n['t']] = max(n['p'], top.get((n['m'], n['t']), 0))
    assert [top[k] % 12 for k in sorted(top)] == [p % 12 for p in TUNE * 2]


def test_tempo(tmp_path):
    (tmp_path / 'core.json').write_text(json.dumps(core()))
    assert transcribe('x.mp3', str(tmp_path), reuse=True, tempo=2)['bpm'] == 200


def test_bad_level(tmp_path):
    with pytest.raises(ValueError): transcribe('x.mp3', str(tmp_path), level='sai')


def test_language_and_alias(tmp_path):
    (tmp_path / 'core.json').write_text(json.dumps(core()))
    text = lambda: pymupdf.open(tmp_path / 'source.pdf')[0].get_text()
    transcribe('x.mp3', str(tmp_path), level='easy', reuse=True, lang='en'); assert 'Easy, Ballad, key of C' in text()
    transcribe('x.mp3', str(tmp_path), level='de', reuse=True, lang='vi'); assert 'Dễ, Ballad, giọng C' in text()
