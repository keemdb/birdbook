"""테마 설정(.streamlit/config.toml)으로 못 하는 모양: 좁은 모바일 폭과 하단 메뉴.

Streamlit의 화면 구조(data-testid, role)에 기대므로 버전을 올리면 확인해 주세요.
"""

STYLE = """<style>
[data-testid="stMainBlockContainer"] { max-width: 32rem; padding: 2rem 1.25rem 7rem; }
[data-testid="stHeader"] { background: transparent; }

/* 탭 메뉴를 화면 아래에 고정 */
[data-testid="stTabs"] [role="tablist"] {
  position: fixed; left: 50%; bottom: 0; transform: translateX(-50%);
  width: min(100%, 32rem); height: auto; gap: 0; z-index: 999;
  background: #fff; border-top: 1px solid #e6e9e8;
  padding: .4rem 0 calc(.6rem + env(safe-area-inset-bottom));
}
[data-testid="stTabs"] [role="tab"] {
  flex: 1; height: auto; justify-content: center; color: #6b716f;
}
[data-testid="stTabs"] [role="tab"] p {
  display: flex; flex-direction: column; align-items: center; gap: .15rem; font-size: .8rem;
}
[data-testid="stTabs"] [role="tab"] p span { font-size: 1.6rem; }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] { color: #153f2e; font-weight: 700; }
/* 위쪽 탭의 밑줄은 하단 메뉴에서는 숨겨요 */
[data-testid="stTabs"] [role="tablist"] ~ *:not([role="tabpanel"]),
[data-testid="stTabs"] [role="tab"] > div:not(:has(p)),
.react-aria-SelectionIndicator { display: none; }
[data-testid="stTabs"] [role="tablist"]::after, [data-testid="stTabs"] [role="tablist"]::before { display: none; }
</style>"""
