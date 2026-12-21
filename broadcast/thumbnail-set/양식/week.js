/* 스킬이 주보를 읽고 매주 새로 쓰는 것. 지금은 견본 글자.
   제목 줄을 직접 나누려면 "앞줄 / 뒷줄"처럼 빗금을 넣는다. */
window.WEEK = {
  week: "견본",
  items: {
    dawn:    { title: "새벽 성경 본문", date: "월 일(요일)", speaker: "설교자 이름" },
    wed:     { title: "수요기도회 설교 제목", ref: "성경 본문", speaker: "설교자 이름" },
    fri:     { title: "금요기도회 설교 제목", ref: "성경 본문", speaker: "설교자 이름" },
    sun12:   { title: "주일예배 설교 제목", ref: "성경 본문", speaker: "설교자 이름" },
    sun3:    { title: "3부 예배 설교 제목", ref: "성경 본문", speaker: "설교자 이름" },
    special: { title: "특별집회 설교 제목", ref: "성경 본문", speaker: "강사 이름" },
    choir:   { title: "찬양 제목", date: "월. 일", team: "성가대 이름" },
    praise2: { date: "월/일", songs: ["첫 번째 곡 제목", "두 번째 곡 제목", "+ 세 번째 곡 제목"] },
    praise3: { date: "월/일", songs: ["첫 번째 곡 제목", "두 번째 곡 제목", "+ 세 번째 곡 제목"] }
  }
};
