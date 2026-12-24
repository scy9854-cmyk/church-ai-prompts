"""글꼴 목록과 글자 폭 재기. 줄 나누기는 실제 글꼴 폭으로 재고, 글꼴 파일이 없으면 근사값을 쓴다."""
import glob
import os
from functools import lru_cache

# key: (ProPresenter 글꼴 이름, family, face, 굵게, 파일 이름 후보, 화면 표시 이름, CSS family)
FONTS = {
    "NanumSquareEB": ("NanumSquareEB", "NanumSquare ExtraBold", "ExtraBold", True,
                      ["NanumSquareEB.ttf", "NanumSquareOTF_acEB.otf"], "나눔스퀘어 ExtraBold", "'NanumSquare ExtraBold','NanumSquareEB'"),
    "Pretendard-Bold": ("Pretendard-Bold", "Pretendard", "Bold", False,
                        ["Pretendard-Bold.otf", "Pretendard-Bold.ttf"], "프리텐다드 Bold", "'Pretendard'"),
    "NanumGothicBold": ("NanumGothicBold", "NanumGothic", "Bold", True,
                        ["NanumGothicBold.ttf"], "나눔고딕 Bold", "'NanumGothic'"),
    "NanumMyeongjoBold": ("NanumMyeongjoBold", "Nanum Myeongjo", "Bold", False,
                          ["NanumMyeongjoBold.ttf"], "나눔명조 Bold", "'Nanum Myeongjo','NanumMyeongjo'"),
}
DEFAULT_FONT = "NanumSquareEB"

_DIRS = [os.path.expanduser("~/Library/Fonts"), "/Library/Fonts", "/System/Library/Fonts",
         r"C:\Windows\Fonts", os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")]


@lru_cache(None)
def font_file(key):
    for name in FONTS.get(key, FONTS[DEFAULT_FONT])[4]:
        for d in _DIRS:
            hit = glob.glob(os.path.join(d, name))
            if hit:
                return hit[0]
    return None


@lru_cache(None)
def _pil(key, size):
    path = font_file(key)
    if not path:
        return None
    from PIL import ImageFont
    return ImageFont.truetype(path, size)


def width(text, key, size):
    """글자 폭(px). 100pt로 재서 비율로 바꾼다."""
    f = _pil(key, 100)
    if f is None:
        em = sum(0.92 if ord(c) > 0x2000 else 0.3 if c == " " else 0.56 for c in text)
        return em * size
    return f.getlength(text) * size / 100


def available():
    return [{"key": k, "name": v[5], "css": v[6], "installed": bool(font_file(k))} for k, v in FONTS.items()]
