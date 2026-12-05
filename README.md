# 탐조도감

새 사진을 올리면 후보를 알려 주고, 확인한 기록을 내 도감에 모읍니다.
`START → check_photo → identify → match_list → END` (사진당 모델 호출 최대 2번, `claude-sonnet-5-5`)

## 설치와 실행 (macOS)

이 폴더(`demos/birdbook`)에서 실행합니다.

```bash
python3.11 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
cp -n .env.example .env
```

`.env`를 편집기로 열어 `ANTHROPIC_API_KEY`를 넣습니다. 키는 채팅이나 Git에 올리지 않습니다.

```bash
./.venv/bin/python -m streamlit run app.py
```

## 사진 올리기

"새 기록" 탭의 입력창을 누르고 복사한 이미지를 붙여넣은 뒤(⌘V / Ctrl+V) Enter를 누릅니다.
입력창의 첨부 버튼이나 끌어다 놓기로도 올릴 수 있습니다.
사진을 올리면 바로 판별합니다(Claude 최대 2번 호출). 도감에는 "도감에 등록"을 눌러야 저장됩니다.

## 새 목록 준비

목록이 없어도 실행되지만 모든 후보가 "확인 필요"로 표시됩니다.
[국가생물다양성 정보공유체계](https://www.kbr.go.kr/content/view.do?menuKey=799&contentKey=174)에서
국가생물종목록 XLSX를 내려받아 `조류` 시트를 변환합니다.

```bash
./.venv/bin/python convert_birdlist.py "$HOME/Downloads/2025년 국가생물종목록_v1.0.xlsx" --sheet 조류 --korean 대표국명 --scientific 학명
```

결과는 `data/birds_kr.csv`입니다. 출처: 국립생물자원관 「국가생물종목록(2025)」.
원본과 변환한 목록은 이용 조건 때문에 Git에 올리지 않습니다.

## 알아 둘 점

- 목록 확인은 이름이 있는지만 봅니다. 판별이 맞는지는 직접 확인하세요.
- JPG와 PNG만 받습니다. 아이폰 HEIC 사진은 JPG로 바꿔서 올리세요.
- 판별할 때 사진이 Anthropic API로 전송됩니다.
- 기록과 사진은 `data/` 폴더에만 저장됩니다.

## 테스트

```bash
./.venv/bin/python -m unittest -v
```

## 접속 범위

`.streamlit/config.toml` 설정으로 이 컴퓨터에서만 접속할 수 있습니다. 이 폴더에서 실행하세요.

## 문서

- [화면 안내와 구조, 배포](docs/guide.md)
- [설계](docs/superpowers/specs/2026-12-05-birdbook-design.md) · [구현 계획](docs/superpowers/plans/2026-12-05-birdbook.md)

배포 주소: https://birdbook-lime.vercel.app
