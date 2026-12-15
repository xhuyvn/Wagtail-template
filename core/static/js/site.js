/* Tiny, dependency-free behaviours: gallery lightbox + YouTube facade. */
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
})();
