function render(userHtml, code) {
  const result = eval(code);
  document.getElementById("out").innerHTML = userHtml;
  return result;
}
