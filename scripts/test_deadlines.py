"""Only one clearly dated application period is read; everything else stays free text."""
from deadlines import apply_end, apply_timing, period


def main():
    good = {'2026.01.19~2026.12.18':'2026-12-18', '2026.1.1.~2026.12.10.':'2026-12-10', '2025. 4. 1. ~ 2026. 3. 31.':'2026-03-31',
            '2023-01-16~2023-02-10':'2023-02-10', '2026/03/03 - 2026/11/30':'2026-11-30'}
    for text, end in good.items():
        assert apply_end(text) == end, text
    for text in ['상시신청', '', None, '매년 1월', '2026.2.2.~11. 30.(예산 집행상황에 따라 변경)', '(1차) 2024.3월중 (2차) 2024.7월중',
                 '2026.12.18~2026.01.19', '2026.02.30~2026.03.31', '2025.04.01~2026.03.31 및 2026.06.01~2026.06.30',
                 '급여의 사유가 발생한 날로부터 5년 이내(2012. 7. 1. 이후 인정된 경우)']:
        assert apply_end(text) is None, text


def timing():
    for text, expected in {'상시신청': ('always', ''), '연중': ('always', ''), '수시 접수': ('always', ''), '신청불필요': ('none', ''),
                           '신청 불필요': ('none', ''), '별도의 신청절차가 없음': ('none', ''), '개인 신청절차 없음': ('none', ''),
                           '매년 1월': ('cycle', '매년 1월'), '매년  1~2월': ('cycle', '매년 1~2월'), '상반기': ('cycle', '상반기'),
                           '연초': ('cycle', '연초')}.items():
        assert apply_timing(text) == expected, text
    for text in ['접수기관 별 상이', '추후 공지', '', None, '2026.01.19~2026.12.18', '2024.1~12월 연중', '자세한 날짜는 시군구청에 따라 다를 수 있음',
                 '2월 말 공고(내용 및 신청기간) 확인 후 방문 신청', '매년 8월 차년도 사업 접수 후 심사 결과를 개별 통보하며 변경될 수 있음']:
        assert apply_timing(text) is None, text
    from deadlines import catalog_fields
    assert catalog_fields('2026.03.03~2026.11.30') == {'apply_start':'2026-03-03', 'apply_end':'2026-11-30'}
    assert catalog_fields('상시신청') == {'apply_kind':'always'} and catalog_fields('매년 1월') == {'apply_kind':'cycle', 'apply_text':'매년 1월'}
    assert catalog_fields('추후 공지') == {} and catalog_fields(None) == {}
    assert period('2026.03.03~2026.11.30') == ('2026-03-03', '2026-11-30') and period('상시') is None


if __name__ == '__main__':
    timing()
    main()
    print('deadlines ok')
