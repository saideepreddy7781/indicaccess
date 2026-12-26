const editor = document.querySelector("#editor"),
  list = document.querySelector("#blocks"),
  box = document.querySelector("#highlight");
let dirty = false,
  drag = null;
function change(order = false) {
  dirty = true;
  if (order) editor.elements.order_ok.checked = false;
  document.querySelector("#status").textContent =
    "Unsaved changes. Save before exporting or changing pages.";
  document
    .querySelectorAll("#export button")
    .forEach((el) => (el.disabled = true));
}
editor.addEventListener("input", () => change());
editor.addEventListener("submit", () => {
  dirty = false;
});
window.addEventListener("beforeunload", (e) => {
  if (dirty) {
    e.preventDefault();
    e.returnValue = "";
  }
});
for (const block of list.children) {
  const role = block.querySelector('[name^="role_"]'),
    lang = block.querySelector("select[name^=lang_]"),
    text = block.querySelector("textarea"),
    href = block.querySelector(".href");
  const refresh = () => {
    href.hidden = role.value !== "link";
    text.lang = lang.value;
  };
  refresh();
  block.oninput = (e) => {
    refresh();
    if (e.target.type !== "checkbox")
      block.querySelector("[type=checkbox]").checked = false;
  };
  const highlight = () => {
    const [x, y, r, b] = block.dataset.box.split(",").map(Number);
    Object.assign(box.style, {
      display: "block",
      left: x * 100 + "%",
      top: y * 100 + "%",
      width: (r - x) * 100 + "%",
      height: (b - y) * 100 + "%",
    });
  };
  block.addEventListener("focusin", highlight);
  block.onmouseenter = highlight;
  block.ondragstart = (e) => {
    drag = block;
    e.dataTransfer.setData("text/plain", block.id);
  };
  block.ondragend = () => (drag = null);
  block.ondragover = (e) => {
    if (drag) e.preventDefault();
  };
  block.ondrop = (e) => {
    if (!drag || drag === block) return;
    e.preventDefault();
    block.before(drag);
    drag = null;
    change(true);
  };
  for (const btn of block.querySelectorAll("button")) {
    btn.onclick = () => {
      if (btn.dataset.move === "1") block.nextElementSibling?.after(block);
      else block.previousElementSibling?.before(block);
      btn.focus();
      change(true);
    };
  }
}
