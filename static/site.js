// QB64Rust website: the menu, the search, the tabs of "Get started" and the word filter.
// Every page works without this script, except the search.
(function () {
  "use strict";

  const root = new URL(document.body.dataset.root || "./", location.href);

  // --- The menu on narrow screens
  const top = document.querySelector(".top");
  const menu = document.querySelector(".menu");
  if (menu) {
    menu.addEventListener("click", () => {
      const open = top.classList.toggle("open");
      menu.setAttribute("aria-expanded", String(open));
    });
  }

  // --- The bar of an earlier version's page: its height, for what stays or scrolls below it
  const kept = document.querySelector(".kept");
  if (kept) {
    new ResizeObserver(() => {
      document.documentElement.style.setProperty("--kept", kept.offsetHeight + "px");
    }).observe(kept);
  }

  // --- Search: the exact word first, then Pagefind's results (design D6)
  const finder = document.getElementById("finder");
  const input = document.getElementById("finder-input");
  const list = finder.querySelector(".results");
  const note = finder.querySelector(".finder-note");
  let words = null;
  let pagefind = null;

  // The same key as build.py's word_key: upper case, no "$", no leading "_".
  function wordKey(s) {
    return s.trim().toUpperCase().replace(/\s+/g, " ").replace(/\$/g, "").replace(/^_/, "");
  }

  function lookupWord(q) {
    const exact = q.trim().toUpperCase();
    const key = wordKey(q);
    const hits = words.filter((w) => wordKey(w[0]) === key);
    hits.sort((a, b) => (a[0] !== exact) - (b[0] !== exact));
    const seen = new Set();
    return hits.filter((w) => !seen.has(w[1]) && seen.add(w[1]));
  }

  async function load() {
    if (location.protocol === "file:") {
      throw new Error("served");
    }
    if (!words) {
      words = await (await fetch(new URL("words.json", root))).json();
    }
    if (!pagefind) {
      pagefind = await import(new URL("pagefind/pagefind.js", root).href);
      await pagefind.options({ baseUrl: root.pathname, excerptLength: 22 });
      pagefind.init();
    }
  }

  function item(href, title, where, excerptHtml) {
    const li = document.createElement("li");
    const a = document.createElement("a");
    a.href = href;
    const b = document.createElement("b");
    b.textContent = title;
    a.appendChild(b);
    if (where) {
      const w = document.createElement("span");
      w.className = "where";
      w.textContent = where;
      a.appendChild(w);
    }
    if (excerptHtml) {
      const e = document.createElement("span");
      e.className = "excerpt";
      e.innerHTML = excerptHtml; // Pagefind encodes the page's text before adding <mark>
      a.appendChild(e);
    }
    li.appendChild(a);
    return li;
  }

  let asked = 0;
  async function search(q) {
    const mine = ++asked;
    q = q.trim();
    if (!q) {
      list.replaceChildren();
      note.textContent = "";
      return;
    }
    try {
      await load();
    } catch (e) {
      note.textContent = e.message === "served"
        ? "Search needs the site to be served, not opened from a folder. Run build.py with --serve."
        : "Search could not start: " + e.message;
      return;
    }
    const found = [];
    const wordPages = new Set();
    for (const [word, page, title] of lookupWord(q)) {
      const href = new URL("docs/reference/" + page + "/", root).href;
      wordPages.add(new URL(href).pathname);
      found.push(item(href, title, word === title ? "Language reference" : "Language reference: " + word, ""));
    }
    const result = await pagefind.debouncedSearch(q);
    if (result === null || mine !== asked) {
      return;
    }
    list.replaceChildren(...found);
    await more(result.results, 0, wordPages, mine);
    if (mine === asked && !list.children.length) {
      note.textContent = "Nothing found for “" + q + "”.";
    } else if (mine === asked) {
      note.textContent = "";
    }
  }

  // Pagefind's results a dozen at a time, with a button for the next dozen.
  const PAGE = 12;
  async function more(results, from, wordPages, mine) {
    const data = await Promise.all(results.slice(from, from + PAGE).map((r) => r.data()));
    if (mine !== asked) {
      return;
    }
    list.querySelector(".more")?.remove();
    const before = list.querySelectorAll("a").length;
    for (const d of data) {
      if (!wordPages.has(new URL(d.url, location.href).pathname)) {
        list.appendChild(item(d.url, d.meta.title || d.url, "", d.excerpt));
      }
    }
    if (results.length > from + PAGE) {
      const li = document.createElement("li");
      li.className = "more";
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = "More results (" + (results.length - from - PAGE) + " more)";
      b.addEventListener("click", async () => {
        const first = await more(results, from + PAGE, wordPages, mine);
        list.querySelectorAll("a")[first]?.focus();
      });
      li.appendChild(b);
      list.appendChild(li);
    }
    return before;
  }

  function openFinder(text) {
    if (!finder.open) {
      finder.showModal();
    }
    if (typeof text === "string") {
      input.value = text;
    }
    input.focus();
    search(input.value);
  }

  input.addEventListener("input", () => search(input.value));
  // A search field's own Escape only clears its text; here Escape closes the search at once.
  input.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      e.preventDefault();
      finder.close();
    }
  });
  for (const b of document.querySelectorAll("[data-search-open]")) {
    b.hidden = false;
    b.addEventListener("click", () => openFinder());
  }
  const big = document.getElementById("bigsearch");
  if (big) {
    big.hidden = false;
    big.addEventListener("input", () => { openFinder(big.value); big.value = ""; });
    big.addEventListener("keydown", (e) => { if (e.key === "Enter") { openFinder(big.value); } });
  }
  document.addEventListener("keydown", (e) => {
    const t = e.target;
    const typing = t instanceof HTMLInputElement || t instanceof HTMLTextAreaElement || t.isContentEditable;
    if (e.key === "/" && !typing && !e.ctrlKey && !e.metaKey && !e.altKey) {
      e.preventDefault();
      openFinder();
    }
  });
  finder.addEventListener("click", (e) => { if (e.target === finder) { finder.close(); } });

  // --- Get started: the two ways to install as tabs, and the visitor's system
  const install = document.querySelector(".install");
  if (install) {
    const panels = Array.from(install.querySelectorAll(".tabpanel"));
    const bar = document.createElement("div");
    bar.className = "tablist";
    bar.setAttribute("role", "tablist");
    bar.setAttribute("aria-label", "How to install");
    const tabs = panels.map((p, i) => {
      const t = document.createElement("button");
      t.type = "button";
      t.id = "tab-" + p.id;
      t.textContent = p.dataset.tabLabel;
      t.setAttribute("role", "tab");
      t.setAttribute("aria-controls", p.id);
      p.setAttribute("role", "tabpanel");
      p.setAttribute("aria-labelledby", t.id);
      t.addEventListener("click", () => select(i));
      t.addEventListener("keydown", (e) => {
        const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (step) {
          e.preventDefault();
          const j = (i + step + tabs.length) % tabs.length;
          select(j);
          tabs[j].focus();
        }
      });
      bar.appendChild(t);
      return t;
    });
    function select(i) {
      panels.forEach((p, j) => { p.hidden = j !== i; });
      tabs.forEach((t, j) => {
        t.setAttribute("aria-selected", String(j === i));
        t.tabIndex = j === i ? 0 : -1;
      });
    }
    install.prepend(bar);
    install.classList.add("tabbed");
    select(0);
    function follow() {
      const id = decodeURIComponent(location.hash.slice(1));
      const el = id && document.getElementById(id);
      const panel = el && el.closest(".tabpanel");
      if (panel) {
        select(panels.indexOf(panel));
        el.scrollIntoView();
      }
    }
    window.addEventListener("hashchange", follow);
    follow();

    const ua = navigator.userAgent;
    const linux = /Linux/.test(ua) && !/Android/.test(ua);
    const mac = /Macintosh|Mac OS X/.test(ua) && !/iPhone|iPad/.test(ua);
    if (linux) {
      const box = document.querySelector(".downloads");
      const order = ["linux code", "windows code", "linux compiler", "windows compiler"];
      const buttons = Array.from(box.children);
      buttons.sort((a, b) => order.indexOf(a.dataset.os + " " + a.dataset.for) - order.indexOf(b.dataset.os + " " + b.dataset.for));
      buttons.forEach((b, i) => {
        b.classList.toggle("main", i === 0);
        b.classList.toggle("light", i !== 0);
        box.appendChild(b);
      });
    }
    if (mac) {
      document.querySelector(".mac-note").hidden = false;
    }
  }

  // --- The word filter of a reference page's sidebar
  const filter = document.getElementById("wordfilter");
  if (filter) {
    filter.hidden = false;
    filter.addEventListener("input", () => {
      const q = filter.value.trim().toUpperCase();
      for (const a of document.querySelectorAll(".wordlist a")) {
        a.hidden = q !== "" && !a.textContent.toUpperCase().includes(q);
      }
    });
  }
})();
