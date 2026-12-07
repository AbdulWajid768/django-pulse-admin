/* Pulse Admin: a popup shown in an in-page dialog has no window.opener, so
   Django's popup scripts could not hand the result back. Point it at the
   page that framed it. Loaded only on popup pages. */
"use strict";
(function () {
  var frame = null;
  try {
    frame = window.frameElement;
  } catch (e) {
    return;
  }
  if (frame && !window.opener && frame.hasAttribute("data-pulse-modal-frame")) {
    window.opener = window.parent;
  }
})();
