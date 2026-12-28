# audio-to-sheet

**Biến file nhạc thành sheet piano hai tay.** Đưa vào một file MP3, nhận về sheet PDF để in và file MIDI để nghe hoặc sửa tiếp.

[English](README.md) · **Tiếng Việt**

![Sheet Ode to Joy do máy nghe và soạn](docs/demo.png)

*Ví dụ thật, chưa sửa tay: máy nghe đoạn "Ode to Joy" tạo từ `examples/make_demo.py`. Giai điệu gần đúng hết, có vài nốt Sol thấp là bắt nhầm từ bè đệm.*

## Làm được gì

- Nhận mọi định dạng ffmpeg đọc được (mp3, wav, m4a, flac…), dài từ 8 giây đến 12 phút.
- Tự nhận ra bài có người hát, bài nhạc nền hay bài độc tấu piano, rồi chọn cách nghe phù hợp.
- Tìm nhịp, giọng, hợp âm và giai điệu.
- Soạn thành bản hai tay với 4 cấp độ và 3 kiểu đệm.
- Chạy hoàn toàn trên máy của bạn, không gửi nhạc đi đâu. Mạng chỉ cần ở lần đầu để tải mô hình.

## Cài đặt

Cần Python 3.12 trở lên và [ffmpeg](https://ffmpeg.org/download.html).

```bash
git clone https://github.com/huuhung11299/audio-to-sheet.git
cd audio-to-sheet
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install .
```

Lần chạy đầu sẽ tự tải các mô hình AI, vài trăm MB. Có GPU NVIDIA hoặc máy Mac chip Apple thì tự dùng, không có thì chạy bằng CPU và chậm hơn.

Đã chạy thử trên macOS (chip Apple). Linux và Windows chưa thử, nếu gặp lỗi hãy mở Issue.

## Dùng thử

```bash
python examples/make_demo.py demo.wav
audio-to-sheet demo.wav out --tempo 2 --title "Ode to Joy"
```

Với bài của bạn:

```bash
audio-to-sheet bai-hat.mp3 out --level de --style pop --title "Tên bài"
```

Đổi cấp độ mà không phải nghe lại từ đầu:

```bash
audio-to-sheet bai-hat.mp3 out --level kho --reuse
```

| Tuỳ chọn | Giá trị | Ý nghĩa |
|---|---|---|
| `--level` | `de`, `vua`, `kho`, `goc` | Dễ, vừa, khó. `goc` chép sát bản đàn, hợp với bài độc tấu piano. Viết `easy`, `medium`, `hard`, `literal` cũng được |
| `--style` | `ballad`, `pop`, `bossa` | Kiểu đệm tay trái (`goc` không dùng) |
| `--title` | chữ | Tên bài in trên sheet |
| `--tempo` | `0.5`, `1`, `2` | Sửa khi máy bắt nhịp nhanh hoặc chậm gấp đôi |
| `--lang` | `vi`, `en` | Ngôn ngữ thông báo và dòng phụ trên sheet. Bỏ trống thì theo máy |
| `--reuse` | | Dùng lại lần nghe trước, chỉ soạn lại |

Gọi từ Python:

```python
from audio_to_sheet import transcribe

info = transcribe("bai-hat.mp3", "out", level="vua", style="ballad", title="Tên bài")
print(info["key"], info["bpm"], info["pages"])
```

## Kết quả trong thư mục `out`

| File | Nội dung |
|---|---|
| `source.pdf` | Sheet để in |
| `score.mid` | MIDI |
| `score.mei` | Bản nhạc dạng [MEI](https://music-encoding.org) |
| `score.json` | Từng nốt kèm vị trí trên trang và thời điểm trong bản thu, để làm app chạy theo nhạc |
| `p0.webp`, `p1.webp`… | Ảnh từng trang |
| `core.json` | Kết quả nghe: nhịp, giọng, hợp âm, giai điệu. Sửa file này rồi chạy `--reuse` để soạn lại |

## Cách hoạt động

1. **Tách tiếng**: [Demucs](https://github.com/adefossez/demucs) tách giọng hát, bass, trống và nhạc cụ.
2. **Bắt nhịp**: [Beat This!](https://github.com/CPJKU/beat_this) tìm phách và đầu ô nhịp.
3. **Nghe nốt**: [Dettato](https://github.com/kobimusic/dettato) cho giọng hát và nhạc cụ, [Transkun](https://github.com/Yujia-Yan/Transkun) cho piano độc tấu.
4. **Tìm hợp âm và giọng**: phân tích chroma bằng [librosa](https://librosa.org), làm mượt bằng Viterbi.
5. **Soạn hai tay**: khớp nốt vào lưới nhịp, đặt giai điệu ở tay phải, viết phần đệm tay trái theo hợp âm, tránh hai tay giẫm nhau.
6. **Khắc nhạc**: [Verovio](https://www.verovio.org) và [PyMuPDF](https://pymupdf.readthedocs.io).

Phần nghe ở `listen.py`, phần soạn và khắc ở `arrange.py`.

## Giới hạn

- Đây là bản nháp tốt để bắt đầu, không thay được người chép nhạc. Hãy nghe lại và sửa.
- Bài nhiều bè, giọng hát nhiều hiệu ứng hoặc nhịp tự do sẽ sai nhiều hơn.
- Chỉ hỗ trợ nhịp 2, 3, 4 phách và nhịp chia ba.
- Phần đệm tay trái được viết theo hợp âm, không phải chép lại từ bản thu (trừ cấp `goc`).
- Chưa xuất MusicXML. Có thể mở `score.mid` hoặc `score.mei` trong MuseScore để sửa.

## Kiểm thử

```bash
pip install -e ".[test]"
pytest
```

## Bản quyền

Mã nguồn theo giấy phép [AGPL-3.0](LICENSE), vì thư viện dùng PyMuPDF bản AGPL. Bạn được dùng, sửa và chia sẻ. Nếu phát hành bản đã sửa hoặc cho người khác dùng nó qua mạng thì phải công khai mã nguồn. Font DejaVu có [giấy phép riêng](src/audio_to_sheet/fonts/LICENSE_DEJAVU).

Các mô hình AI được tải từ nơi phát hành gốc và theo giấy phép của từng dự án.

Sheet làm từ bài hát còn bản quyền vẫn thuộc quyền của tác giả bài đó. Hãy xin phép trước khi phát hành hoặc bán.
