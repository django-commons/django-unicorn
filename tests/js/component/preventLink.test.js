import test from "ava";
import { getComponent } from "../utils.js";

const LINK = `<a href="/release/1" unicorn:click.prevent="open(1)"><span>v1.0</span></a>`;

/**
 * Fires an event and returns whether the default was prevented, and the names of the called methods.
 */
function fire(content, selector, options = {}, eventType = "click") {
  const component = getComponent(`
<div unicorn:id="5jypjiyb" unicorn:name="text-inputs" unicorn:meta="GXzew3Km">
  ${content}
</div>`);
  const calls = [];
  component.callMethod = (name) => calls.push(name);

  const el = component.root.querySelector(selector);
  const { MouseEvent } = el.ownerDocument.defaultView;
  const event = new MouseEvent(eventType, {
    bubbles: true,
    cancelable: true,
    ...options,
  });

  // JSDOM does not implement navigation, so cancel the event after the component has seen it
  let prevented;
  el.ownerDocument.defaultView.addEventListener(eventType, (e) => {
    prevented = e.defaultPrevented;
    e.preventDefault();
  });
  el.dispatchEvent(event);

  return { prevented, calls, queue: component.actionQueue };
}

["metaKey", "ctrlKey", "shiftKey"].forEach((key) => {
  test(`${key} click on a link is left to the browser`, (t) => {
    const { prevented, calls } = fire(LINK, "a", { [key]: true });

    t.false(prevented);
    t.deepEqual(calls, []);
  });

  test(`${key} click on a child of a link is left to the browser`, (t) => {
    const { prevented, calls } = fire(LINK, "span", { [key]: true });

    t.false(prevented);
    t.deepEqual(calls, []);
  });

  test(`${key} click on a button runs the action`, (t) => {
    const { prevented, calls } = fire(
      `<button unicorn:click.prevent="open(1)">v1.0</button>`,
      "button",
      { [key]: true }
    );

    t.true(prevented);
    t.deepEqual(calls, ["open(1)"]);
  });
});

["a", "span"].forEach((selector) => {
  test(`plain click on ${selector} runs the action`, (t) => {
    const { prevented, calls } = fire(LINK, selector);

    t.true(prevented);
    t.deepEqual(calls, ["open(1)"]);
  });
});

test("modifier click on a link without prevent runs the action", (t) => {
  const { prevented, calls } = fire(
    `<a href="/release/1" unicorn:click="open(1)">v1.0</a>`,
    "a",
    { metaKey: true }
  );

  t.false(prevented);
  t.deepEqual(calls, ["open(1)"]);
});

test("modifier click on an anchor without href runs the action", (t) => {
  const { prevented, calls } = fire(
    `<a unicorn:click.prevent="open(1)">v1.0</a>`,
    "a",
    { metaKey: true }
  );

  t.true(prevented);
  t.deepEqual(calls, ["open(1)"]);
});

test("other events with a modifier key run the action", (t) => {
  const { prevented, calls } = fire(
    `<a href="/release/1" unicorn:mousedown.prevent="open(1)">v1.0</a>`,
    "a",
    { metaKey: true },
    "mousedown"
  );

  t.true(prevented);
  t.deepEqual(calls, ["open(1)"]);
});

test("modifier click on a link does not change the queue", (t) => {
  const { queue } = fire(
    `<a href="/release/1" unicorn:click.prevent="open(1)"><input unicorn:model.lazy="name" value="new"></a>`,
    "a",
    { metaKey: true }
  );

  t.deepEqual(queue, []);
});
