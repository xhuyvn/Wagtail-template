// Draftail "wordcount" control: words and reading time in the editor's bottom toolbar.
// Registered in Python by core/rich_text.py (ControlFeature).
(function () {
  "use strict";
  if (!window.draftail || !window.React) return;

  var WORDS_PER_MINUTE = 200;
  var english = (document.documentElement.lang || "").toLowerCase().indexOf("en") === 0;

  function countWords(text) {
    var words = text.trim().match(/\S+/g);
    return words ? words.length : 0;
  }

  function label(words) {
    if (!words) return english ? "0 words" : "0 từ";
    var minutes = Math.max(1, Math.round(words / WORDS_PER_MINUTE));
    return english
      ? words + (words === 1 ? " word" : " words") + " · ~" + minutes + " min read"
      : words + " từ · ~" + minutes + " phút đọc";
  }

  function WordCount(props) {
    var text = props.getEditorState().getCurrentContent().getPlainText(" ");
    return window.React.createElement(
      "div",
      { className: "draftail-wordcount", "data-testid": "draftail-wordcount", "aria-live": "polite" },
      label(countWords(text))
    );
  }

  window.draftail.registerPlugin({ type: "wordcount", meta: WordCount }, "controls");
})();
