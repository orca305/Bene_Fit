"""Search by optional conditions; no personal values in rendered server HTML."""
from html import escape


def guided_body(query=""):
    return f"""<section id="guided-search" data-query="{escape(query,quote=True)}">
<div class="hero-band"><div class="container">
<h1 id="headline" aria-live="polite">어떤 지원을 찾아볼까요?</h1>
<noscript><div class="note">조건으로 찾으려면 JavaScript가 필요합니다. 개인정보는 서버로 보내지 않습니다.</div></noscript>
<fieldset id="guided-controls" disabled class="plain-fieldset">
<div id="purpose-tiles" class="tiles" role="group" aria-label="지원 분야"></div>
<p class="chips-title">내 조건 · 모두 선택이에요</p>
<div id="condition-chips" class="chips"></div>
<div id="condition-editor" class="editor hidden"></div>
<div class="reset-row"><button type="button" id="reset-conditions" class="reset-button">모두 지우기</button></div>
<form id="search-form" class="hero-search" role="search"><label for="search-input" class="visually-hidden">제도 이름이나 필요한 도움 검색</label>
<input id="search-input" type="search" maxlength="200" placeholder="제도 이름이나 필요한 도움 검색"><button type="submit">검색</button></form>
</fieldset></div></div>
<div class="container results">
<p id="guided-results-status" role="status" aria-live="polite"></p>
<div id="result-lists"></div>
<details id="family-section" class="panel"><summary>가족 정보 저장·불러오기</summary>
<p class="meta">나이·지역·가족 조건은 이 브라우저에서만 쓰며 저장하면 암호로 잠가 보관합니다. 검색어·지원 분야·주거 및 생활비의 지원 종류만 이 PC의 검색 서버로 보내며 외부 AI로 전송하지 않습니다.</p>
<div class="form-actions"><button type="button" id="load-family" class="secondary">저장한 가족 정보 불러오기</button><button id="show-save-family" class="secondary" type="button">지금 조건 저장</button></div>
<p id="guided-message" role="status" aria-live="polite"></p>
<section id="family-unlock" class="panel hidden"><h2>저장한 가족 정보</h2>
<form id="family-unlock-form"><label for="family-unlock-password">보관 암호</label><input id="family-unlock-password" type="password" minlength="10" maxlength="256" autocomplete="current-password" required>
<div class="form-actions"><button type="submit">잠금 해제</button><button id="close-family-unlock" type="button" class="secondary">불러오지 않고 계속</button><button id="delete-families" type="button" class="danger">저장한 가족 정보 삭제</button></div></form><p id="family-unlock-status" role="status"></p></section>
<div id="family-picker" class="panel hidden"><h2>어느 가족의 정보를 사용할까요?</h2><div id="family-options" class="form-actions"></div></div>
<section id="save-family-panel" class="panel hidden"><h2>선택 · 가족 정보 암호화 저장</h2><p class="meta">저장하지 않아도 결과를 볼 수 있습니다. 저장하는 경우에만 보관 암호가 필요합니다. 암호는 보관하지 않으며 분실하면 복구할 수 없습니다.</p>
<form id="family-save-form"><label for="family-password">보관 암호 · 10자 이상</label><input id="family-password" type="password" minlength="10" maxlength="256" autocomplete="new-password" required>
<label for="family-password-confirm">보관 암호 확인</label><input id="family-password-confirm" type="password" minlength="10" maxlength="256" autocomplete="new-password" required>
<label class="storage-option"><input id="family-remember" type="checkbox">이 브라우저에 계속 저장 · 선택하지 않으면 이번 탭에만 암호화 보관</label>
<div class="form-actions"><button type="submit">암호화 저장</button><button id="cancel-save-family" type="button" class="secondary">저장하지 않기</button></div></form><p id="family-save-status" role="status"></p></section>
</details></div></section>"""
