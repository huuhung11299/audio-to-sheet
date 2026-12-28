"""audio-to-sheet: biến file nhạc thành sheet piano hai tay (PDF, MIDI, MEI)."""
import os

__version__ = '0.1.0'
LEVELS = ('de', 'vua', 'kho', 'goc')
STYLES = ('ballad', 'pop', 'bossa')


def transcribe(audio, out, level='vua', style='ballad', title=None, reuse=False, tempo=None):
    """Nghe `audio`, ghi sheet vào thư mục `out`, trả về dict thông tin (số trang, giọng, tốc độ…).

    reuse=True: dùng lại core.json có sẵn trong `out`, chỉ soạn lại. Đổi cấp hay kiểu thì khỏi nghe lại từ đầu.
    tempo=2 hoặc .5: máy bắt nhịp chậm hay nhanh gấp đôi thì sửa lại; 1: giữ đúng nhịp nghe được; None: tự đoán.
    """
    if level not in LEVELS: raise ValueError(f'level phải là một trong {LEVELS}')
    if style not in STYLES: raise ValueError(f'style phải là một trong {STYLES}')
    from . import arrange
    core = os.path.join(out, 'core.json')
    if not (reuse and os.path.exists(core)):
        from . import listen  # nạp torch, chỉ khi thật sự cần nghe
        listen.main(audio, out)
    return arrange.main(core, out, level, style, title or os.path.splitext(os.path.basename(audio))[0], tempo)
