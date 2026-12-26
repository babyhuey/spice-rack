(function () {
  var bar = document.getElementById("error-bar");
  var text = document.getElementById("error-text");
  var generic = "Something went wrong. Reload and try again.";
  function show(message) {
    text.textContent = message;
    bar.hidden = false;
  }
  document.body.addEventListener("htmx:responseError", function (e) {
    var xhr = e.detail.xhr;
    var plain = (xhr.getResponseHeader("Content-Type") || "").indexOf("text/plain") === 0;
    show((xhr.status === 400 || xhr.status === 404) && plain && xhr.responseText ? xhr.responseText : generic);
  });
  document.body.addEventListener("htmx:sendError", function () {
    show(generic);
  });
  document.body.addEventListener("htmx:beforeRequest", function () {
    bar.hidden = true;
  });
  document.getElementById("error-close").addEventListener("click", function () {
    bar.hidden = true;
  });
})();
