/* Tiny, dependency-free behaviours: gallery lightbox, YouTube facade, light/dark toggle, disclosure
 * panels, article table of contents, reading progress and Aurora's golden dust. */
(function () {
  "use strict";

  // ---- YouTube facade: load the youtube-nocookie iframe only on click ----
  document.addEventListener("click", function (event) {
    var button = event.target.closest(".yt-facade__button");
    if (!button) return;
    var wrapper = button.closest("[data-youtube-id]");
    var id = wrapper && wrapper.getAttribute("data-youtube-id");
    if (!id || !/^[A-Za-z0-9_-]{11}$/.test(id)) return;
    var iframe = document.createElement("iframe");
    iframe.src = "https://www.youtube-nocookie.com/embed/" + id + "?autoplay=1&rel=0";
    iframe.title = "YouTube video";
    iframe.allow = "accelerometer; autoplay; encrypted-media; gyroscope; picture-in-picture";
    iframe.allowFullscreen = true;
    iframe.loading = "lazy";
    wrapper.replaceChildren(iframe);
    wrapper.classList.add("yt-facade--loaded");
  });

  // ---- Lightbox for [data-lightbox] links inside a [data-gallery] ----
  var overlay, img, caption, items = [], index = 0, lastFocus = null;

  function build() {
    overlay = document.createElement("div");
    overlay.className = "lightbox";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.hidden = true;
    overlay.innerHTML =
      '<button type="button" class="lightbox__close" aria-label="Close">&times;</button>' +
      '<button type="button" class="lightbox__prev" aria-label="Previous">&#8249;</button>' +
      '<figure class="lightbox__figure"><img alt=""><figcaption></figcaption></figure>' +
      '<button type="button" class="lightbox__next" aria-label="Next">&#8250;</button>';
    document.body.appendChild(overlay);
    img = overlay.querySelector("img");
    caption = overlay.querySelector("figcaption");
    overlay.addEventListener("click", function (e) {
      if (e.target === overlay || e.target.closest(".lightbox__close")) close();
      else if (e.target.closest(".lightbox__prev")) show(index - 1);
      else if (e.target.closest(".lightbox__next")) show(index + 1);
    });
  }

  function show(i) {
    index = (i + items.length) % items.length;
    var link = items[index];
    img.src = link.href;
    img.alt = link.getAttribute("data-caption") || "";
    caption.textContent = link.getAttribute("data-caption") || "";
  }

  function open(link) {
    if (!overlay) build();
    items = Array.prototype.slice.call(link.closest("[data-gallery]").querySelectorAll("[data-lightbox]"));
    lastFocus = document.activeElement;
    show(items.indexOf(link));
    overlay.hidden = false;
    document.documentElement.classList.add("lightbox-open");
    overlay.querySelector(".lightbox__close").focus();
  }

  function close() {
    overlay.hidden = true;
    img.removeAttribute("src");
    document.documentElement.classList.remove("lightbox-open");
    if (lastFocus) lastFocus.focus();
  }

  document.addEventListener("click", function (event) {
    var link = event.target.closest("[data-lightbox]");
    if (!link || event.metaKey || event.ctrlKey) return;
    event.preventDefault();
    open(link);
  });

  document.addEventListener("keydown", function (event) {
    if (!overlay || overlay.hidden) return;
    if (event.key === "Escape") close();
    else if (event.key === "ArrowLeft") show(index - 1);
    else if (event.key === "ArrowRight") show(index + 1);
  });

  var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---- Light/dark toggle (initial theme is applied in <head> by partials/theme_init.html) ----
  document.addEventListener("click", function (event) {
    if (!event.target.closest("[data-theme-toggle]")) return;
    var root = document.documentElement;
    var next = root.classList.contains("dark") ? "light" : "dark";
    root.classList.toggle("dark", next === "dark");
    root.style.colorScheme = next;
    try { localStorage.setItem("theme", next); } catch (e) { /* storage unavailable */ }
  });

  // ---- Disclosure panels (mobile menu, header search): [data-disclosure] with aria-controls ----
  function setPanel(button, open) {
    var panel = document.getElementById(button.getAttribute("aria-controls"));
    if (!panel) return;
    button.setAttribute("aria-expanded", open ? "true" : "false");
    panel.hidden = !open;
    if (open) {
      var first = panel.querySelector("input, a, button");
      if (first) first.focus();
    }
  }
  document.addEventListener("click", function (event) {
    var button = event.target.closest("[data-disclosure]");
    if (button) setPanel(button, button.getAttribute("aria-expanded") !== "true");
  });
  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape") return;
    document.querySelectorAll('[data-disclosure][aria-expanded="true"]').forEach(function (button) {
      setPanel(button, false);
      button.focus();
    });
  });
  // Ctrl/⌘ K opens the header search
  document.addEventListener("keydown", function (event) {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      var input = document.querySelector("[data-search-shortcut]");
      if (!input) return;
      event.preventDefault();
      var panel = input.closest("[data-search-panel]");
      var toggle = panel && document.querySelector('[data-disclosure][aria-controls="' + panel.id + '"]');
      if (toggle && panel.hidden) setPanel(toggle, true);
      input.focus();
    }
  });

  // ---- Header gets a solid veil once the page scrolls ----
  var scrollHeader = document.querySelector("[data-scroll-header]");
  if (scrollHeader) {
    var onScroll = function () { scrollHeader.classList.toggle("is-scrolled", window.scrollY > 24); };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  // ---- Table of contents from the article's h2/h3 headings: [data-toc-source] -> [data-toc] ----
  function slugify(text, used) {
    var base = text.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/g, "d")
      .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "muc";
    var id = base, n = 2;
    while (used[id] || document.getElementById(id)) id = base + "-" + n++;
    used[id] = true;
    return id;
  }
  var tocSource = document.querySelector("[data-toc-source]");
  var tocTargets = document.querySelectorAll("[data-toc]");
  if (tocSource && tocTargets.length) {
    var heads = tocSource.querySelectorAll("h2, h3");
    var used = {};
    if (heads.length >= 2) {
      var links = [];
      tocTargets.forEach(function (target) {
        var list = target.querySelector("ol") || target;
        heads.forEach(function (h) {
          if (!h.id) h.id = slugify(h.textContent, used);
          var li = document.createElement("li");
          var a = document.createElement("a");
          a.href = "#" + h.id;
          a.textContent = h.textContent;
          if (h.tagName === "H3") li.className = "toc-h3";
          li.appendChild(a);
          list.appendChild(li);
          links.push(a);
        });
        target.hidden = false;
      });
      if ("IntersectionObserver" in window) {
        var io = new IntersectionObserver(function (entries) {
          entries.forEach(function (entry) {
            if (!entry.isIntersecting) return;
            links.forEach(function (a) {
              if (a.getAttribute("href") === "#" + entry.target.id) a.setAttribute("aria-current", "true");
              else a.removeAttribute("aria-current");
            });
          });
        }, { rootMargin: "-90px 0px -65% 0px" });
        heads.forEach(function (h) { io.observe(h); });
      }
    }
  }

  // ---- Reading progress bar: [data-reading-progress] tracks [data-reading-target] ----
  var bar = document.querySelector("[data-reading-progress]");
  var readTarget = document.querySelector("[data-reading-target]");
  if (bar && readTarget) {
    var fill = bar.firstElementChild;
    var onRead = function () {
      var r = readTarget.getBoundingClientRect();
      var total = Math.max(r.height - window.innerHeight * 0.6, 1);
      var p = Math.min(1, Math.max(0, -r.top / total));
      fill.style.transform = "scaleX(" + p + ")";
      bar.setAttribute("aria-valuenow", Math.round(p * 100));
    };
    onRead();
    window.addEventListener("scroll", onRead, { passive: true });
    window.addEventListener("resize", onRead);
  }

  // ---- Golden dust: <canvas data-particles="34"> (Aurora). Static when reduced motion is on. ----
  document.querySelectorAll("canvas[data-particles]").forEach(function (canvas) {
    var ctx = canvas.getContext && canvas.getContext("2d");
    if (!ctx) return;
    var count = parseInt(canvas.getAttribute("data-particles"), 10) || 26;
    var dpr = Math.min(window.devicePixelRatio || 1, 2), w = 0, h = 0, raf = 0, visible = true;
    function resize() {
      w = canvas.clientWidth; h = canvas.clientHeight;
      canvas.width = w * dpr; canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    resize();
    var dots = [];
    for (var i = 0; i < count; i++) {
      dots.push({ x: Math.random(), y: Math.random(), r: 0.6 + Math.random() * 1.8,
        v: 0.00012 + Math.random() * 0.00028, phase: Math.random() * Math.PI * 2 });
    }
    function draw(t) {
      ctx.clearRect(0, 0, w, h);
      dots.forEach(function (d) {
        if (!reduced) {
          d.y -= d.v * 16;
          if (d.y < -0.02) { d.y = 1.02; d.x = Math.random(); }
        }
        var tw = reduced ? 0.8 : 0.55 + 0.45 * Math.sin(t / 900 + d.phase);
        var x = d.x * w + (reduced ? 0 : Math.sin(t / 2200 + d.phase) * 6), y = d.y * h;
        var g = ctx.createRadialGradient(x, y, 0, x, y, d.r * 5);
        g.addColorStop(0, "rgba(255,236,190," + 0.95 * tw + ")");
        g.addColorStop(0.35, "rgba(242,207,141," + 0.45 * tw + ")");
        g.addColorStop(1, "rgba(242,207,141,0)");
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.arc(x, y, d.r * 5, 0, Math.PI * 2);
        ctx.fill();
      });
      if (!reduced && visible) raf = requestAnimationFrame(draw);
    }
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (entries) {
        visible = entries[0].isIntersecting;
        cancelAnimationFrame(raf);
        if (visible) raf = requestAnimationFrame(draw);
      }).observe(canvas);
    }
    if ("ResizeObserver" in window) new ResizeObserver(resize).observe(canvas);
    raf = requestAnimationFrame(draw);
  });
})();
