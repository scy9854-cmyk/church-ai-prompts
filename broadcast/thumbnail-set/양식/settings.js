/* 처음 한 번만 정하는 것 */
window.SETTINGS = {
  church: "",            // 비워 두면 주보에서 읽어 적는다
  bulletin: {
    places: [],          // 주보가 올라오는 곳. 두 곳까지, 먼저 볼 곳부터. 폴더 경로나 http 주소
    when: "",            // 확인할 때. 예: "토 20:00" (주보가 확정된 뒤로)
    again: "1시간", times: 3   // 아직 없으면 다시 볼 간격과 횟수
  },
  songs: "찬양곡",        // 이번 주일 찬양곡 파일(2027-01-10.md)이 있는 폴더
  palette: "",           // 색 3안에서 고른 것
  logo: "",
  use: ["dawn", "wed", "fri", "sun12", "sun3", "special", "choir", "praise2", "praise3"],
  photos: {},
  titleScale: 1,
  services: {}
};
