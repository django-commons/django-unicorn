import test from "ava";
import { getEl } from "../utils.js";
import { Element } from "../../../src/django_unicorn/static/unicorn/js/element.js";

const html = `
<div unicorn:id="5jypjiyb" unicorn:meta="GXzew3Km">
  <p unicorn:click="outer"><span><b id="inner">x</b></span></p>
</div>`;

test("ancestors are not created until they are needed", (t) => {
  const el = getEl(html, "#inner");
  let count = 0;

  Object.defineProperty(el, "parentElement", {
    get() {
      count += 1;
      return this.parentNode;
    },
  });

  const element = new Element(el);
  t.is(count, 0);

  t.is(element.parent.el.tagName, "SPAN");
  t.true(count > 0);
});

test("getUnicornParent skips elements without unicorn attributes", (t) => {
  const parent = new Element(getEl(html, "#inner")).getUnicornParent();

  t.is(parent.el.tagName, "P");
  t.is(parent.actions[0].name, "outer");
});

test("parent is null at the top of the document", (t) => {
  const el = getEl(html, "#inner");

  t.is(new Element(el.ownerDocument.documentElement).parent, null);
});
