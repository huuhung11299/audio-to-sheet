import argparse, json
from . import LEVELS, STYLES, transcribe


def main():
    p = argparse.ArgumentParser(prog='audio-to-sheet', description='Biến file nhạc thành sheet piano hai tay.')
    p.add_argument('audio', help='file nhạc (mp3, wav, m4a…), dài 8 giây đến 12 phút')
    p.add_argument('out', help='thư mục ghi kết quả')
    p.add_argument('-l', '--level', choices=LEVELS, default='vua', help='de = dễ, vua = vừa, kho = khó, goc = chép sát bản đàn')
    p.add_argument('-s', '--style', choices=STYLES, default='ballad', help='kiểu đệm tay trái')
    p.add_argument('-t', '--title', help='tên bài in trên sheet (mặc định: tên file)')
    p.add_argument('--tempo', type=float, choices=(.5, 1, 2), help='sửa nhịp khi máy bắt nhanh hoặc chậm gấp đôi')
    p.add_argument('--reuse', action='store_true', help='dùng lại lần nghe trước trong thư mục kết quả, chỉ soạn lại')
    print(json.dumps(transcribe(**vars(p.parse_args())), ensure_ascii=False))


if __name__ == '__main__': main()
