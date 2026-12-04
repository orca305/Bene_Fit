"""Search by optional conditions; no personal values in rendered server HTML."""
from html import escape


def guided_body(query=""):
    return f"""<section id="guided-search" data-query="{escape(query,quote=True)}">
<div class="hero-band"><div class="container">
<h1 id="headline" aria-live="polite">어떤 지원을 찾아볼까요?</h1>
<noscript><div class="note">조건으로 찾으려면 JavaScript가 필요합니다. 개인정보는 서버로 보내지 않습니다.</div></noscript>
<fieldset id="guided-controls" disabled class="plain-fieldset">
<div id="purpose-tiles" class="tiles" role="group" aria-label="지원 분야"></div>
<div class="mode-row" role="group" aria-label="찾는 방법"><button type="button" id="use-family" class="mode-button">내 설정으로 찾기</button><button type="button" id="open-sidebar" class="mode-button">조건 직접 설정</button></div>
<div id="family-quick" class="editor hidden"><div class="editor-head"><h2>내 설정으로 찾기</h2><button type="button" id="close-family" class="text-button">닫기</button></div>
<p id="family-quick-message" role="status"></p>
<form id="family-unlock-form" class="editor-number hidden"><label for="family-unlock-password" class="visually-hidden">보관 암호</label><input id="family-unlock-password" type="password" minlength="10" maxlength="256" autocomplete="current-password" placeholder="보관 암호" required><button type="submit">잠금 해제</button></form>
<div id="family-options" class="editor-options"></div><p class="meta"><a href="/account">계정에서 가족 등록·수정</a></p></div>
<form id="search-form" class="hero-search" role="search"><label for="search-input" class="visually-hidden">제도 이름이나 필요한 도움 검색</label>
<input id="search-input" type="search" maxlength="200" placeholder="제도 이름이나 필요한 도움 검색"><button type="submit">검색</button></form>
</fieldset></div></div>
<div class="container search-layout">
<aside class="side-panel">
<details id="sidebar-panel" open><summary>조건 직접 설정 <span>모두 선택이에요</span></summary>
<form id="condition-form" onsubmit="return false"></form>
<button type="button" id="reset-conditions" class="reset-button">모두 지우기</button></details></aside>
<div class="results">
<div id="condition-chips" class="chips" aria-label="선택한 조건"></div>
<p id="guided-results-status" role="status" aria-live="polite"></p>
<div id="result-lists"></div>
</div></div></div></section>"""


def family_body():
    return """<section id="family-manager" class="panel"><h2>내 정보·가족 정보</h2>
<p class="meta">여기에 저장한 정보는 모든 검색에 적용돼요. 이 브라우저에만 암호로 잠가 저장하며 서버로 보내지 않아요. 암호를 잊으면 복구할 수 없어요.</p>
<noscript><div class="note">가족 정보를 관리하려면 JavaScript가 필요합니다.</div></noscript>
<fieldset id="family-controls" disabled class="plain-fieldset">
<p id="manager-message" role="status" aria-live="polite"></p>
<form id="unlock-family" class="hidden"><label for="unlock-family-password">보관 암호</label><input id="unlock-family-password" type="password" minlength="10" maxlength="256" autocomplete="current-password" required>
<div class="form-actions"><button type="submit">잠금 해제</button></div><div id="locked-actions" class="form-actions"></div></form>
<div id="family-list" class="hidden"><div id="family-cards" class="family-cards"></div>
<div class="form-actions"><button type="button" id="add-family">+ 가족 추가</button><button type="button" id="lock-family" class="secondary">잠그기</button></div><div id="list-actions" class="form-actions"></div></div>
<form id="family-form" class="hidden"><h3 id="family-form-title" tabindex="-1">가족 추가</h3>
<div class="fields"><div><label for="member-name">이름(별명) · 선택</label><input id="member-name" maxlength="20" autocomplete="off"></div>
<div><label for="member-role">대상</label><select id="member-role"></select></div>
<div><label for="member-region">지역</label><select id="member-region"></select></div>
<div><label for="member-district">시·군·구</label><select id="member-district"></select></div>
<div><label for="member-age">만 나이</label><input id="member-age" type="number" min="0" max="120" step="1" inputmode="numeric"></div>
<div><label for="member-marriage">혼인 상태</label><select id="member-marriage"></select></div>
<div><label for="member-work">활동 상황</label><select id="member-work"></select></div>
<div><label for="member-school">학업 상태</label><select id="member-school"></select></div>
<div><label for="member-tenure">거주 형태</label><select id="member-tenure"></select></div></div>
<fieldset class="plain-fieldset"><legend>해당하는 상황 · 여러 개 선택</legend><div id="member-groups" class="tag-list"></div></fieldset>
<div id="new-password-fields" class="fields hidden"><div><label for="new-password">보관 암호 · 10자 이상</label><input id="new-password" type="password" minlength="10" maxlength="256" autocomplete="new-password"></div>
<div><label for="new-password-confirm">보관 암호 확인</label><input id="new-password-confirm" type="password" minlength="10" maxlength="256" autocomplete="new-password"></div>
<label class="storage-option"><input id="member-remember" type="checkbox">이 브라우저에 계속 저장 · 선택하지 않으면 이번 탭에만 보관</label></div>
<div class="form-actions"><button type="submit">저장</button><button type="button" id="cancel-family" class="secondary">취소</button></div></form>
</fieldset></section>"""
