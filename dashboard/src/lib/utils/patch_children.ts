/**
 * Make `current` hold what `next` holds, keeping the elements that are already
 * there. Replacing them all would restart their animations and drop the hover
 * and tooltip under the pointer on every redraw.
 *
 * An element is kept when the one in its place has the same tag and the same
 * `data-key`; otherwise the new one moves in, with its event handlers.
 */
export function patchChildren(current: Element, next: Element): void {
  const wanted = Array.from(next.childNodes);
  const present = Array.from(current.childNodes);

  for (const extra of present.slice(wanted.length)) extra.remove();

  wanted.forEach((want, index) => {
    const have = present[index];
    if (!have) {
      current.append(want);
    } else if (have.nodeName !== want.nodeName || keyOf(have) !== keyOf(want)) {
      have.replaceWith(want);
    } else if (want.nodeType === 1) {
      patchAttributes(have as Element, want as Element);
      patchChildren(have as Element, want as Element);
    } else if (have.nodeValue !== want.nodeValue) {
      have.nodeValue = want.nodeValue;
    }
  });
}

function keyOf(node: Node): string | null {
  return node.nodeType === 1
    ? (node as Element).getAttribute("data-key")
    : null;
}

function patchAttributes(current: Element, next: Element): void {
  for (const name of current.getAttributeNames()) {
    if (!next.hasAttribute(name)) current.removeAttribute(name);
  }
  for (const name of next.getAttributeNames()) {
    const value = next.getAttribute(name) ?? "";
    if (current.getAttribute(name) !== value) current.setAttribute(name, value);
  }
}
