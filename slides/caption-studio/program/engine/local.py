"""한 교회만 쓰는 기능의 빈자리. 공개판에는 넣지 않았다(ready가 늘 False라 관련 화면과 주소가 모두 꺼진다)."""
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(HERE, "local_church")
CFG = {}
ready = False


class Bad(ValueError):
    """화면에 그대로 보여 줄 말."""


def rules_for(svc, items):
    return []
