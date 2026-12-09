function render(userHtml) {
  el.innerHTML = DOMPurify.sanitize(userHtml);
}
