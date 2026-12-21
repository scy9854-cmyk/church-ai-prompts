/* 기본값 — 예배 9종의 배치와 색. 이 파일은 고치지 않고, 바꿀 것만 settings.js에 적는다. */
window.DEFAULTS = {
  order: ["dawn", "wed", "fri", "sun12", "sun3", "special", "choir", "praise2", "praise3"],
  services: {
    dawn:    { name: "새벽",       tag: "새벽기도회",    type: "sermon", colors: ["#001a36", "#003460", "#2a6a9e"], titleColor: "#FFDE59", motif: "rays" },
    wed:     { name: "수요",       tag: "수요기도회",    type: "sermon", colors: ["#12a585", "#3fcaa6", "#9fe9d4"], motif: "rings" },
    fri:     { name: "금요",       tag: "금요기도회",    type: "sermon", colors: ["#36099a", "#5E17EB", "#9a7bff"], motif: "stars" },
    sun12:   { name: "주일1-2부",  tag: "주일예배 설교", type: "sermon", colors: ["#f0643c", "#ff9a76", "#ffc9b0"], motif: "window" },
    sun3:    { name: "주일3부",    tag: "주일 3부 설교", type: "sermon", colors: ["#1b3fa8", "#2f6fe0", "#4fc3f7"], motif: "waves" },
    special: { name: "특별행사",   tag: "특별집회",      type: "sermon", colors: ["#e8531e", "#f5821f", "#ffbf3c"], motif: "sun" },
    choir:   { name: "성가대",     tag: "성가대",        type: "choir",  colors: ["#0a232d", "#12404d", "#1f6470"] },
    praise2: { name: "2부찬양",    tag: "주일 2부 예배 찬양", type: "praise", big: "PRAISE WORSHIP", colors: ["#b07a00", "#f2b705", "#ffd43b"] },
    praise3: { name: "3부찬양",    tag: "주일 3부 예배 찬양", type: "praise", big: "SUNDAY WORSHIP", colors: ["#172554", "#6366f1", "#5eead4"] }
  }
};
