"""Yuklanadigan rasm va videolarni tekshirish."""
import os

ALLOWED_VIDEO_EXT = {'.mp4', '.webm', '.mov', '.m4v'}
MAX_VIDEO_MB = 50
MAX_VIDEOS_PER_UPLOAD = 5


def valid_videos(files):
    """(to'g'ri videolar, xatolar ro'yxati) qaytaradi."""
    good, errors = [], []
    for f in files[:MAX_VIDEOS_PER_UPLOAD]:
        ext = os.path.splitext(f.name)[1].lower()
        if ext not in ALLOWED_VIDEO_EXT:
            errors.append(f'«{f.name}» — video formati mos emas (mp4, webm yoki mov bo‘lsin).')
        elif f.size > MAX_VIDEO_MB * 1024 * 1024:
            errors.append(f'«{f.name}» — hajmi {MAX_VIDEO_MB} MB dan oshmasin.')
        else:
            good.append(f)
    if len(files) > MAX_VIDEOS_PER_UPLOAD:
        errors.append(f'Bir safar ko‘pi bilan {MAX_VIDEOS_PER_UPLOAD} ta video yuklash mumkin.')
    return good, errors
