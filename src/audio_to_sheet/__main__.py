import argparse, json
from . import ALIAS, LEVELS, STYLES, transcribe
from .lang import L, pick


def main():
    k = argparse.ArgumentParser(add_help=False); k.add_argument('--lang', choices=('en', 'vi')); pick(k.parse_known_args()[0].lang)
    p = argparse.ArgumentParser(prog='audio-to-sheet', description=L('Biến file nhạc thành sheet piano hai tay.', 'Turn an audio file into two-hand piano sheet music.'))
    p.add_argument('audio', help=L('file nhạc (mp3, wav, m4a…), dài 8 giây đến 12 phút', 'audio file (mp3, wav, m4a…), 8 seconds to 12 minutes long'))
    p.add_argument('out', help=L('thư mục ghi kết quả', 'output folder'))
    p.add_argument('-l', '--level', choices=(*ALIAS, *LEVELS), default='medium', metavar='LEVEL', help='easy, medium, hard, literal (de, vua, kho, goc)')
    p.add_argument('-s', '--style', choices=STYLES, default='ballad', help=L('kiểu đệm tay trái', 'left-hand pattern'))
    p.add_argument('-t', '--title', help=L('tên bài in trên sheet (mặc định: tên file)', 'title printed on the sheet (default: file name)'))
    p.add_argument('--tempo', type=float, choices=(.5, 1, 2), help=L('sửa nhịp khi máy bắt nhanh hoặc chậm gấp đôi', 'fix a beat detected at double or half speed'))
    p.add_argument('--reuse', action='store_true', help=L('dùng lại lần nghe trước trong thư mục kết quả, chỉ soạn lại', 're-arrange from the previous analysis without listening again'))
    p.add_argument('--lang', choices=('en', 'vi'), help=L('ngôn ngữ thông báo và dòng phụ trên sheet', 'language of messages and of the sheet subtitle'))
    print(json.dumps(transcribe(**vars(p.parse_args())), ensure_ascii=False))


if __name__ == '__main__': main()
