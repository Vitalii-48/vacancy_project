// Block a second submit while the first one runs (a double click would spend 2 requests).
// The buttons are NOT disabled: a disabled button would not send its "action".
document.querySelectorAll("form[data-once]").forEach(function (form) {
  form.addEventListener("submit", function (event) {
    if (form.dataset.sent) {
      event.preventDefault();
      return;
    }
    form.dataset.sent = "1";
    document.getElementById("wait").hidden = false;
  });
});
// After "Back" the browser may restore the page from its cache: unlock the form.
window.addEventListener("pageshow", function () {
  document.querySelectorAll("form[data-once]").forEach(function (form) {
    delete form.dataset.sent;
  });
  document.getElementById("wait").hidden = true;
});
