# 오늘의 공공일자리 블로그 게시 절차

- 블로그: https://today-gonggong.blogspot.com/ (blog id 6683510427695638744)
- 데이터 수집: GitHub Actions `update.yml`이 매일 06:30 KST에 `site/data/jobs.json`을 갱신한다.
- 매일 게시는 Claude 예약 작업이 아래 순서로 한다. 공통 원칙·댓글·보고 규칙은 운영 지침(비공개)에 있다.

## 원칙
- **시킨 것만 바꾼다.** 글 본문은 `build_post.py`가 만든 그대로 넣고 고치지 않는다. 커밋은 `data/posted.json`만 한다. 다른 파일은 바꾸지 않는다.
- **비밀값은 출력하지 않는다.** 인증키는 `.env`와 GitHub 시크릿(`DATA_GO_KR_KEY`)에만 있다.
- **"완료" 전에 직접 확인한다.** 게시 후 공개 글과 피드로 제목·공고 수·라벨 수를 .json 값과 대조한다.

## 매일 게시 순서
1. **중복 방지(최우선).** 오늘(KST) 날짜 제목("M월 D일(요일) 전국 공공기관 채용공고…")의 글이 이미 있는지 블로그 첫 화면과 블로거 대시보드(임시보관 포함)에서 확인한다. 이미 있으면 절대 새로 올리지 않고 "이미 게시됨"으로 보고만 한다.
2. **오늘 데이터인지 확인.** 저장소를 얕게 clone해 `site/data/jobs.json`의 `updated`가 오늘(KST)인지 본다. 오늘 데이터가 아니면 게시하지 않고 보고한다(어제 데이터로 '오늘' 글을 쓰지 않는다).
3. **글 만들기.** `python build_post.py`로 `out/post_YYYYMMDD.html`과 `.json`(제목·라벨·new)을 만든다. `new`가 0이면 게시하지 않는다.
4. **게시(자동 게시, 운영자 승인 2026-12-17).** 운영자 PC의 내장 브라우저로 블로거 새 글을 열어 `.json`의 제목과 라벨을 넣고, HTML 모드에서 본문 HTML을 그대로 넣어 바로 게시한다.
   - 편집기가 HTML 모드면 `.CodeMirror` 요소의 `CodeMirror.setValue(html)`를 쓴다.
   - 라벨: 빈 곳 클릭만으로는 저장되지 않은 적이 있다(2026-12-18). 마지막 추천 항목을 클릭하고 JS로 change 이벤트와 blur를 보낸 뒤 업데이트한다.
5. **확인.** 공개 글을 열고 `https://today-gonggong.blogspot.com/feeds/posts/default?alt=json`으로 제목, 공고 수, 라벨 수가 `.json`과 같은지 대조한다. 다르면 고치고 문제로 보고한다.
6. **게시 기록.** 게시가 확인되면 `python build_post.py --mark-posted`를 실행하고 `data/posted.json`만 커밋("YYYY-MM-DD 게시 기록")해 main에 push한다(`git -c push.negotiate=true push`).
