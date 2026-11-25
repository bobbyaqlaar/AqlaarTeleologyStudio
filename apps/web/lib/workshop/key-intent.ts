/**
 * Whether a workshop slide key was aimed at the slides or at a control.
 *
 * The workshop listens on `window`, because the presenter's Space has to work
 * when focus is on `body`, and because Base UI portals its popups out of the
 * workshop container. So the target decides, not the subtree.
 */

/** The part of an element this decision reads. An `HTMLElement` satisfies it. */
export interface KeyTargetNode {
  readonly tagName: string;
  readonly isContentEditable?: boolean;
  getAttribute(name: string): string | null;
  readonly parentElement: KeyTargetNode | null;
}

export type WorkshopKeyIntent = "next" | "previous" | null;

/** Native controls that own Space or an arrow key. */
const CONTROL_TAGS: ReadonlySet<string> = new Set([
  "BUTTON",
  "INPUT",
  "OPTION",
  "SELECT",
  "TEXTAREA",
]);

/** ARIA widget roles that own Space or an arrow key. */
const CONTROL_ROLES: ReadonlySet<string> = new Set([
  "button",
  "checkbox",
  "combobox",
  "listbox",
  "menu",
  "menubar",
  "menuitem",
  "menuitemcheckbox",
  "menuitemradio",
  "option",
  "radio",
  "radiogroup",
  "searchbox",
  "slider",
  "spinbutton",
  "switch",
  "tab",
  "tablist",
  "textbox",
  "treeitem",
]);

/**
 * True when the target, or an ancestor, owns the key itself.
 *
 * Ancestors count: `keydown` targets an inner node for a contenteditable
 * region, for a portaled option row, and for a button whose label or icon is a
 * nested element.
 *
 * An `<a>` is deliberately not a control here. Space does not activate a link,
 * so treating the focused "Exit workshop" link as one would only stop the
 * presenter advancing after tabbing to it.
 */
function targetOwnsKey(target: KeyTargetNode | null): boolean {
  for (let node = target; node; node = node.parentElement) {
    if (CONTROL_TAGS.has(node.tagName.toUpperCase())) {
      return true;
    }
    if (node.isContentEditable === true) {
      return true;
    }
    const role = node.getAttribute("role");
    if (role) {
      for (const token of role.trim().split(/\s+/)) {
        if (CONTROL_ROLES.has(token.toLowerCase())) {
          return true;
        }
      }
    }
  }
  return false;
}

/**
 * The slide move this key asks for, or `null` when the workshop should not act
 * — either the key is not one of its own, or the control that has focus owns
 * it. `null` is not "go back" and not "slide 0": the caller does nothing,
 * `preventDefault` included.
 */
export function workshopKeyIntent(
  key: string,
  target: KeyTargetNode | null,
): WorkshopKeyIntent {
  if (key !== " " && key !== "ArrowRight" && key !== "ArrowLeft") {
    return null;
  }
  if (targetOwnsKey(target)) {
    return null;
  }
  return key === "ArrowLeft" ? "previous" : "next";
}
