"""User-operated Hugging Face login; secrets never enter chat or project files.

Uses the already installed official Hub library read-only. Only its standard
per-user credential cache is written by the official login function.
"""
from pathlib import Path
import getpass
import logging
import sys

PROJECT=Path(__file__).resolve().parents[1]
SITE=PROJECT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages'

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    print('Hugging Face 프로그램 로그인')
    print('읽기 전용(Read) 토큰을 붙여넣고 Enter를 누르십시오.')
    print('입력은 화면에 표시되지 않으며 채팅·프로젝트·Git 자격 증명에 저장하지 않습니다.')
    sys.path.insert(0,str(SITE))
    logging.disable(logging.CRITICAL)
    from huggingface_hub import login
    token=None
    try:
        token=getpass.getpass('HF read token: ')
        if not token.startswith('hf_') or len(token)>1024 or any(c.isspace() for c in token):
            print('토큰 형식을 확인하십시오.');return 1
        login(token=token,add_to_git_credential=False)
        print('로그인 완료. 이 창을 닫고 채팅에서 완료라고 알려주십시오.')
        return 0
    except Exception as error:
        print('로그인을 완료하지 못했습니다. 오류 유형: '+type(error).__name__)
        return 1
    finally:
        token=None
        input('Enter를 누르면 창을 닫습니다. ')

if __name__=='__main__':raise SystemExit(main())
