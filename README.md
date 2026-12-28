# audio-to-sheet

**Turn an audio file into two-hand piano sheet music.** Give it an MP3, get a printable PDF and a MIDI file.

**English** · [Tiếng Việt](README.vi.md)

![Ode to Joy, transcribed and arranged automatically](docs/demo.png)

*Unedited output for the clip made by `examples/make_demo.py`. The melody is mostly right; a few low Gs were picked up from the accompaniment.*

## Features

- Reads anything ffmpeg can decode, from 8 seconds to 12 minutes long.
- Detects vocal songs, instrumentals and solo piano, and handles each differently.
- Finds beats, key, chords and melody.
- Arranges for two hands: 4 difficulty levels, 3 accompaniment styles.
- Runs locally. A network connection is only needed once, to download the models.

## Install

Requires Python 3.12+ and [ffmpeg](https://ffmpeg.org/download.html).

```bash
git clone https://github.com/huuhung11299/audio-to-sheet.git
cd audio-to-sheet
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install .
```

The first run downloads a few hundred MB of models. CUDA and Apple Silicon GPUs are used when available. Tested on macOS (Apple Silicon) only; please open an issue if Linux or Windows gives you trouble.

## Use

```bash
python examples/make_demo.py demo.wav
audio-to-sheet demo.wav out --tempo 2 --title "Ode to Joy"
```

With your own song, then again at another level without listening twice:

```bash
audio-to-sheet song.mp3 out --level easy --style pop --title "My song"
audio-to-sheet song.mp3 out --level hard --reuse
```

| Option | Values | Meaning |
|---|---|---|
| `--level` | `easy`, `medium`, `hard`, `literal` | Difficulty. `literal` stays close to the recording, best for solo piano |
| `--style` | `ballad`, `pop`, `bossa` | Left-hand pattern (ignored by `literal`) |
| `--title` | text | Title printed on the sheet |
| `--tempo` | `0.5`, `1`, `2` | Fix a beat detected at double or half speed |
| `--lang` | `en`, `vi` | Language of messages and of the sheet subtitle. Follows your system by default |
| `--reuse` | | Re-arrange from the previous analysis without listening again |

```python
from audio_to_sheet import transcribe
info = transcribe("song.mp3", "out", level="medium", style="ballad", title="My song")
```

## Output files

| File | Content |
|---|---|
| `source.pdf` | Printable sheet |
| `score.mid` | MIDI |
| `score.mei` | [MEI](https://music-encoding.org) score |
| `score.json` | Every note with its page position and time in the recording, for play-along apps |
| `p0.webp`, `p1.webp`… | Page images |
| `core.json` | Raw analysis: beats, key, chords, melody. Edit it, then re-run with `--reuse` |

## How it works

[Demucs](https://github.com/adefossez/demucs) separates the stems, [Beat This!](https://github.com/CPJKU/beat_this) finds the beats, [Dettato](https://github.com/kobimusic/dettato) and [Transkun](https://github.com/Yujia-Yan/Transkun) transcribe notes, [librosa](https://librosa.org) chroma plus Viterbi smoothing gives the chords. A rule-based arranger then writes both hands, and [Verovio](https://www.verovio.org) with [PyMuPDF](https://pymupdf.readthedocs.io) engraves the score.

## Limitations

- Treat the result as a first draft: listen, then correct it.
- Dense mixes, heavy vocal effects and free tempo cause more mistakes.
- Only 2, 3 and 4 beat meters and triple subdivision are supported.
- The left hand is written from the chords, not transcribed (except at level `literal`).
- No MusicXML export yet. Open `score.mid` or `score.mei` in MuseScore to edit.

## Tests

```bash
pip install -e ".[test]"
pytest
```

## License

[AGPL-3.0](LICENSE), because it relies on the AGPL edition of PyMuPDF. You may use, modify and share it; if you distribute a modified version or offer it over a network, you must publish its source. The DejaVu fonts have [their own license](src/audio_to_sheet/fonts/LICENSE_DEJAVU). Models are downloaded from their original publishers under their own terms.

Sheet music made from a copyrighted song is still covered by that song's copyright. Get permission before publishing or selling it.
