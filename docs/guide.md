# 탐조도감 화면 안내

새 사진을 올리면 후보를 알려 주고, 확인한 기록을 내 도감에 모으는 Streamlit 앱입니다.

> 아래 화면의 새 그림, 기록, 판별 내용은 **문서용 예시**입니다. 실제 모델의 판별 결과가 아닙니다.

## 주요 장면

| 1. 홈 | 2. 도감 |
| --- | --- |
| <img src="images/1-home.jpg" width="320" alt="최근 기록을 게시글처럼 보여 주는 홈"> | <img src="images/2-species.jpg" width="320" alt="만난 새를 종별로 모은 도감"> |
| 기록 요약과 최근 기록. 여기서 삭제합니다. | 만난 새를 종별로 모아 봅니다. |

| 3. 붙여넣기 | 4. 판별 | 5. 등록 |
| --- | --- | --- |
| <img src="images/3-paste.jpg" width="250" alt="입력창에 사진을 붙여넣은 모습"> | <img src="images/4-result.jpg" width="250" alt="판별 결과와 그래프 경로"> | <img src="images/5-register.jpg" width="250" alt="이름, 날짜, 장소를 확인하고 등록"> |
| 복사한 사진을 붙여넣고 Enter. | 자동으로 판별합니다. | 확인한 뒤 "도감에 등록". |

## 동작 구조

```
START → check_photo ─(새 아님 / 오류)→ END
             └(새)→ identify → match_list → END
```

| 단계 | 하는 일 | 모델 호출 |
| --- | --- | --- |
| `check_photo` | 사진에 새가 있는지 확인 | `claude-sonnet-5-5` 1번 |
| `identify` | 후보 1~3개, 확신, 근거 | `claude-sonnet-5-5` 1번 |
| `match_list` | 국가생물종목록과 이름 대조 | 없음 |

| 파일 | 역할 |
| --- | --- |
| `app.py`, `theme.py` | 화면 |
| `graph.py` | LangGraph 판별 |
| `photos.py` | 회전 보정, 축소, 위치 정보 제거 |
| `birdlist.py`, `convert_birdlist.py` | 새 목록 대조와 변환 |
| `storage.py` | SQLite 도감 저장 |
| `vercel_app.py`, `vercel_main.py` | Vercel 배포 |

설치와 실행은 [README](../README.md)를 보세요.

## Vercel 배포

```bash
vercel deploy --prod
vercel env add ANTHROPIC_API_KEY production
vercel deploy --prod
```

키는 `vercel env add`가 물을 때 직접 입력하고, 넣은 뒤 다시 배포해야 적용됩니다.

공개 배포판은 로컬 실행과 다릅니다.

- 로그인이 없어 **주소를 아는 누구나** 판별(키 주인에게 비용 발생)하고, 기록을 보거나 지울 수 있습니다. Anthropic Console에서 사용 한도를 설정하세요.
- 기록은 서버의 임시 폴더에 있어 언제든 사라집니다. 서버가 여러 개면 방문마다 다른 기록이 보일 수 있습니다.
- 새 목록 파일은 배포하지 않아 모든 후보가 "확인 필요"로 표시됩니다.
- 배포 화면은 입력창 대신 '사진 고르기 · 붙여넣기' 칸을 씁니다. 누르고 파일을 고르거나 ⌘V / Ctrl+V로 붙여넣으면 바로 판별합니다. 3MB가 넘는 사진은 브라우저에서 줄여 보내므로 촬영일이 자동으로 채워지지 않습니다.

## 한계

- 판별이 맞는지는 보장하지 않습니다. "목록에 있음"은 이름이 목록에 있다는 뜻입니다.
- JPG와 PNG만 받습니다.
- 기록 수정 기능은 없습니다.
