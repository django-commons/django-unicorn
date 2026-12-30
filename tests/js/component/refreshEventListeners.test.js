import test from "ava";
import { getComponent } from "../utils.js";

const html = `
<div unicorn:id="5jypjiyb" unicorn:name="text-inputs" unicorn:meta="GXzew3Km">
  <p unicorn:key="paragraph">text</p>
  <input id="name" unicorn:model.defer="name"></input>
</div>`;

function change(component, el, value) {
  const event = component.document.createEvent("HTMLEvents");
  event.initEvent("input", true, true);
  el.value = value;
  el.dispatchEvent(event);
}

test("elements do not pile up after updates", (t) => {
  const component = getComponent(html);
  const keys = component.keyEls.length;
  const models = component.modelEls.length;

  t.is(keys, 1);
  t.is(models, 1);

  component.refreshEventListeners();
  component.refreshEventListeners();

  t.is(component.keyEls.length, keys);
  t.is(component.modelEls.length, models);
});

test("a model has one listener, also after it is removed and added again", (t) => {
  const component = getComponent(html);
  const { el } = component.modelEls[0];
  let listeners = 0;
  const { addEventListener } = el;

  el.addEventListener = (...args) => {
    listeners += 1;
    addEventListener.apply(el, args);
  };

  component.refreshEventListeners();

  const parent = el.parentNode;
  parent.removeChild(el);
  component.refreshEventListeners();
  t.is(component.modelEls.length, 0);

  parent.appendChild(el);
  component.refreshEventListeners();
  t.is(component.modelEls.length, 1);
  t.is(listeners, 0);

  change(component, el, "Ada");
  t.is(component.actionQueue.length, 1);
});
