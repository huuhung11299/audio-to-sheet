"""Ngôn ngữ thông báo và dòng phụ trên sheet / Language of messages and sheet subtitle."""
import os

current = 'en'


def pick(lang=None):
    global current
    lang = lang or next((os.environ[k] for k in ('AUDIO_TO_SHEET_LANG', 'LC_ALL', 'LC_MESSAGES', 'LANG') if os.environ.get(k)), 'en')
    current = 'vi' if lang.lower().startswith('vi') else 'en'


def L(vi, en): return vi if current == 'vi' else en
