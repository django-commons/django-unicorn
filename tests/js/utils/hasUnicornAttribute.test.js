import test from "ava";
import { getEl } from "../utils.js";
import { hasUnicornAttribute } from "../../../src/django_unicorn/static/unicorn/js/utils.js";

test("unicorn attribute", (t) => {
  t.true(hasUnicornAttribute(getEl("<p class='a' unicorn:click='b'></p>")));
});

test("short attribute", (t) => {
  t.true(hasUnicornAttribute(getEl("<p u:model='b'></p>")));
});

test("no unicorn attribute", (t) => {
  t.false(hasUnicornAttribute(getEl("<p class='unicorn:' data-u:x='a'></p>")));
  t.false(hasUnicornAttribute(getEl("<p></p>")));
});

test("text does not have attributes", (t) => {
  t.false(hasUnicornAttribute(getEl("<p>text</p>").firstChild));
});
