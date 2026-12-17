/*
 * Vietnamese-friendly slugs in the Wagtail editor.
 *
 * Wagtail's own transliteration (Django's urlify map) turns "đ" into "dj" and drops
 * letters such as "ả", so "Giá vàng đi lên" became "gia-vang-dji-len". Strip the
 * diacritics before Wagtail's slug controller sees the text; it then leaves the plain
 * ASCII alone. core.slugs.AsciiSlugMixin applies the same rule on save.
 */
(function () {
  "use strict";

  function deaccent(text) {
    return String(text)
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/đ/g, "d")
      .replace(/Đ/g, "D");
  }

  // Capture phase on the slug input runs before the controller's own listeners.
  document.addEventListener(
    "w-sync:check",
    function (event) {
      if (event.detail && typeof event.detail.value === "string") event.detail.value = deaccent(event.detail.value);
    },
    true
  );
  document.addEventListener(
    "w-sync:apply",
    function (event) {
      if (event.detail && typeof event.detail.value === "string") event.detail.value = deaccent(event.detail.value);
    },
    true
  );
  // A slug typed by hand is cleaned up by Wagtail on blur.
  document.addEventListener(
    "blur",
    function (event) {
      var input = event.target;
      if (input && input.matches && input.matches('input[data-controller~="w-slug"]')) input.value = deaccent(input.value);
    },
    true
  );

  window.wagtailViSlug = { deaccent: deaccent };
})();
