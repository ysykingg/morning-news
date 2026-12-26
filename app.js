// 화면 동작: 탭/스와이프 이동, 관심·무관심 학습. 표시 기록은 이 휴대폰 브라우저에만 저장된다.
(function () {
  var KEY = "news-votes", MAX_VOTES = 1000;
  var tabs = [].slice.call(document.querySelectorAll("nav button"));
  var main = document.querySelector("main");

  function show(i, dir) {
    if (i < 0 || i >= tabs.length) return;
    tabs.forEach(function (t, n) {
      t.classList.toggle("on", n === i);
      var s = document.getElementById(t.dataset.k);
      s.classList.remove("from-l", "from-r");
      s.classList.toggle("on", n === i);
      if (n === i && dir) s.classList.add(dir > 0 ? "from-r" : "from-l");
    });
    scrollTo(0, 0);
  }
  function current() { return tabs.findIndex(function (t) { return t.classList.contains("on"); }); }
  tabs.forEach(function (t, i) { t.onclick = function () { show(i, i - current()); }; });

  // 왼쪽으로 밀면 다음 분야, 오른쪽으로 밀면 이전 분야
  var start = null;
  main.addEventListener("touchstart", function (e) {
    start = e.touches.length === 1 ? { x: e.touches[0].clientX, y: e.touches[0].clientY } : null;
  }, { passive: true });
  main.addEventListener("touchend", function (e) {
    if (!start) return;
    var dx = e.changedTouches[0].clientX - start.x, dy = e.changedTouches[0].clientY - start.y;
    start = null;
    if (Math.abs(dx) < 60 || Math.abs(dx) < Math.abs(dy) * 1.5) return;
    show(current() + (dx < 0 ? 1 : -1), dx < 0 ? 1 : -1);
  }, { passive: true });
  main.addEventListener("touchcancel", function () { start = null; });

  var memory = {};
  function load() {
    try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return memory; }
  }
  function save(v) {
    memory = v;
    try { localStorage.setItem(KEY, JSON.stringify(v)); } catch (e) {}
  }
  // 태그별 가중치 = 그 태그가 붙은 기사에 준 +1/-1의 합 (-5 ~ +5)
  function weights(votes) {
    var w = Object.create(null);
    Object.keys(votes).forEach(function (id) {
      votes[id].tags.forEach(function (t) { w[t] = (w[t] || 0) + votes[id].v; });
    });
    Object.keys(w).forEach(function (t) { w[t] = Math.max(-5, Math.min(5, w[t])); });
    return w;
  }
  function mark(li, vote) {
    li.classList.toggle("down", vote === -1);
    li.querySelectorAll(".act button").forEach(function (b) {
      b.classList.toggle("on", Number(b.dataset.v) === vote);
    });
  }

  // 펼쳐 본 기사는 흐리게 표시한다. 기록은 7일간 보관.
  var READ_KEY = "news-read", READ_DAYS = 7, readMemory = {};
  function loadRead() {
    try { return JSON.parse(localStorage.getItem(READ_KEY)) || {}; } catch (e) { return readMemory; }
  }
  function markRead(li) {
    var read = loadRead(), now = Date.now();
    Object.keys(read).forEach(function (k) { if (now - read[k] > READ_DAYS * 864e5) delete read[k]; });
    JSON.parse(li.dataset.links).forEach(function (link) { read[link] = now; });
    readMemory = read;
    try { localStorage.setItem(READ_KEY, JSON.stringify(read)); } catch (e) {}
    li.classList.add("read");
  }
  function showRead() {
    var read = loadRead();
    document.querySelectorAll("section li").forEach(function (li) {
      li.classList.toggle("read", JSON.parse(li.dataset.links).some(function (link) { return read[link]; }));
    });
  }
  // toggle 이벤트는 위로 전달되지 않아 capture로 받는다.
  main.addEventListener("toggle", function (e) {
    if (e.target.open) markRead(e.target.closest("li"));
  }, true);

  // 순서는 페이지를 열 때만 바꾼다(누르는 순간 기사가 움직이지 않도록).
  function arrange() {
    var votes = load(), w = weights(votes);
    document.querySelectorAll("section ol").forEach(function (ol) {
      var rows = [].slice.call(ol.children).map(function (li, n) {
        var tags = JSON.parse(li.dataset.tags);
        var score = tags.reduce(function (sum, t) { return sum + (w[t] || 0); }, 0);
        // 제목 단어로 대신한 태그는 정확도가 낮아 절반만 반영
        if (li.dataset.ai !== "1") score /= 2;
        score = Math.max(-8, Math.min(8, score));
        var vote = votes[li.dataset.id] ? votes[li.dataset.id].v : 0;
        mark(li, vote);
        // 원래 순위에서 점수 1점당 2칸 이동. 가장 중요한 3건은 항상 화면에 남긴다.
        var key = n - score * 2 + (vote === -1 ? 100 : 0);
        if (n < 3) key = Math.min(key, TOP_N - 1);
        return { li: li, key: key, n: n };
      });
      rows.sort(function (a, b) { return a.key - b.key || a.n - b.n; });
      rows.forEach(function (r, i) {
        r.li.classList.toggle("over", i >= TOP_N);
        ol.appendChild(r.li);
      });
    });
    taste(w);
  }
  function taste(w) {
    var list = Object.keys(w).filter(function (t) { return w[t]; }).sort(function (a, b) { return w[b] - w[a]; });
    var like = list.filter(function (t) { return w[t] > 0; }).slice(0, 5);
    var dislike = list.filter(function (t) { return w[t] < 0; }).slice(-5).reverse();
    function fmt(t) { return t + "(" + (w[t] > 0 ? "+" : "") + w[t] + ")"; }
    document.getElementById("taste").textContent = list.length
      ? "선호: " + (like.map(fmt).join(", ") || "-") + " / 비선호: " + (dislike.map(fmt).join(", ") || "-")
      : "기사를 펼쳐 관심·무관심을 누르면 다음에 열 때부터 순서에 반영됩니다.";
  }

  main.addEventListener("click", function (e) {
    var b = e.target.closest(".act button");
    if (!b) return;
    var li = b.closest("li"), votes = load(), id = li.dataset.id, v = Number(b.dataset.v);
    var same = votes[id] && votes[id].v === v;
    delete votes[id];
    if (!same) votes[id] = { v: v, tags: JSON.parse(li.dataset.tags), at: Date.now() };
    var ids = Object.keys(votes);
    if (ids.length > MAX_VOTES) {
      ids.sort(function (x, y) { return votes[x].at - votes[y].at; });
      delete votes[ids[0]];
    }
    save(votes);
    mark(li, same ? 0 : v);
    taste(weights(votes));
  });
  document.getElementById("reset").onclick = function () {
    if (confirm("저장된 관심·무관심 기록을 모두 지울까요?")) { save({}); arrange(); }
  };
  arrange();
  showRead();
})();
