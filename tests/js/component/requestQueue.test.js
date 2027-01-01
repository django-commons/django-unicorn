import test from "ava";
import fetchMock from "fetch-mock";
import { getComponent, getDocument } from "../utils.js";
import { MorphdomMorpher } from "../../../src/django_unicorn/static/unicorn/js/morphers/morphdom.js";
import { components } from "../../../src/django_unicorn/static/unicorn/js/store.js";
import { send } from "../../../src/django_unicorn/static/unicorn/js/messageSender.js";

// `fetch` is a global, so these tests can't run at the same time
const serial = test.serial;

const HTML = `
<div unicorn:id="5jypjiyb" unicorn:name="text-inputs" unicorn:meta="checksum-0">
  <input id="name" unicorn:model.debounce-1="name" unicorn:dirty.class="dirty">
  <input id="deferred" unicorn:model.defer="deferred">
  <button id="a" unicorn:click="a">A</button>
  <button id="b" unicorn:click.disable="b" unicorn:loading.class="loading">B</button>
  <button id="cancel" unicorn:click.discard="cancel">Cancel</button>
  <span id="spinner" unicorn:loading unicorn:target="b">Loading</span>
</div>`;

const wait = (ms = 5) =>
  new Promise((resolve) => {
    setTimeout(resolve, ms);
  });

async function waitFor(condition) {
  for (let i = 0; i < 100 && !condition(); i++) {
    await wait();
  }

  if (!condition()) {
    throw Error(`Timed out: ${condition}`);
  }
}

/**
 * Gets a component that is merged with the real `morphdom`, and the requests it sent. A request
 * stays in flight until `respond` is called on it.
 */
function setup(data, html = HTML) {
  const component = getComponent(
    html,
    undefined,
    undefined,
    data || { name: "World", deferred: "", dismissed: false, muted: 0 }
  );
  const morphdom = new MorphdomMorpher({});
  component.morpher = {
    morph: (el, html) =>
      morphdom.morph(el, getDocument(html).body.firstElementChild),
  };
  component.walker = (el, callback) =>
    [...el.querySelectorAll("*")].forEach((child) => callback(child));
  // `getComponent` replaces the document
  component.attachedEventTypes = [];
  component.init();
  component.refreshEventListeners();

  const requests = [];
  global.fetch = fetchMock.sandbox().post(
    "/test/text-inputs",
    (_, options) =>
      new Promise((resolve) => {
        requests.push({ body: JSON.parse(options.body), respond: resolve });
      })
  );

  return { component, requests, $: (id) => component.document.getElementById(id) };
}

/** The response of the server, with a new checksum and hash. */
function ok(request, version, data, extra) {
  const epoch = request.body.meta.split(":")[2];

  return {
    id: "5jypjiyb",
    data: { ...request.body.data, ...data },
    dom: HTML.replace("checksum-0", `checksum-${version}`),
    meta: `checksum-${version}:hash-${version}:${epoch}`,
    errors: {},
    return: {},
    ...extra,
  };
}

const names = (request) =>
  request.body.actionQueue.map((a) => a.payload.value ?? a.payload.name);

function type(el, value) {
  el.value = value;
  el.dispatchEvent(new el.ownerDocument.defaultView.Event("input"));
}

serial("overlapping actions keep both changes", async (t) => {
  const { component, requests, $ } = setup();

  $("a").click();
  await waitFor(() => requests.length === 1);
  $("b").click();
  await wait(20);

  t.is(requests.length, 1, "The second action has to wait for the first response");

  requests[0].respond(ok(requests[0], 1, { dismissed: true }));
  await waitFor(() => requests.length === 2);

  t.deepEqual(names(requests[1]), ["b"]);
  t.true(requests[1].body.data.dismissed);
  t.true(requests[1].body.meta.startsWith("checksum-1:hash-1:"));

  requests[1].respond(ok(requests[1], 2, { muted: 5 }));
  await waitFor(() => component.checksum === "checksum-2");

  t.true(component.data.dismissed);
  t.is(component.data.muted, 5);
});

serial("waiting method calls are sent one at a time and in order", async (t) => {
  const { component, requests, $ } = setup();

  $("a").click();
  await waitFor(() => requests.length === 1);

  for (const method of ["first", "second"]) {
    component.callMethod(method, 0, []);
    await wait();
  }

  // The server only returns the result, e.g. a redirect, of the last method in a request
  requests[0].respond(ok(requests[0], 1));
  await waitFor(() => requests.length === 2);
  requests[1].respond(ok(requests[1], 2));
  await waitFor(() => requests.length === 3);

  t.deepEqual(requests.map(names), [["a"], ["first"], ["second"]]);
});

serial("waiting inputs are sent together, unless only one has a partial", async (t) => {
  const { component, requests, $ } = setup();
  const input = (value, partials) => {
    component.actionQueue.push({
      type: "syncInput",
      payload: { name: "name", value },
      partials,
    });
    send(component);
  };

  $("a").click();
  await waitFor(() => requests.length === 1);
  input("1", []);
  input("2", []);
  input("3", [{ id: "a" }]);

  requests[0].respond(ok(requests[0], 1));
  await waitFor(() => requests.length === 2);
  requests[1].respond(ok(requests[1], 2));
  await waitFor(() => requests.length === 3);

  t.deepEqual(requests.map(names), [["a"], ["1", "2"], ["3"]]);
});

serial("different components do not wait for each other", async (t) => {
  const first = setup();
  const second = setup();
  // Both use the last `fetch`
  const { requests } = second;

  first.$("a").click();
  await waitFor(() => requests.length === 1);
  second.$("b").click();
  await waitFor(() => requests.length === 2);

  t.deepEqual(requests.map(names), [["a"], ["b"]]);
});

serial("a response does not change what another component has in flight", async (t) => {
  const first = setup();
  const second = setup();
  const { requests } = second;
  components.first = first.component;
  components.second = second.component;

  first.$("a").click();
  type(second.$("name"), "typed");
  await waitFor(() => requests.length === 2);
  const request = requests.find((r) => names(r)[0] === "a");
  request.respond(ok(request, 1));
  await waitFor(() => first.component.currentActionQueue === null);

  t.is(second.component.currentActionQueue.length, 1);
  t.is(second.component.lastTriggeringElements.length, 1);
  delete components.first;
  delete components.second;
});

const UNUSUAL_RESPONSES = {
  "a server error": () => ({ status: 500 }),
  "a network error": () => ({ throws: new Error("offline") }),
  "an error in the response": () => ({ error: "Something failed" }),
  "a 304": () => ({ status: 304 }),
  "a stale epoch": (request) => ok(request, 1, {}, { meta: "checksum-1:hash-1:1" }),
};

Object.entries(UNUSUAL_RESPONSES).forEach(([name, getResponse]) => {
  serial(`waiting actions are sent after ${name}`, async (t) => {
    const { component, requests } = setup();
    component.latestActionEpoch = 2;
    const errors = [];
    const onError = (method) => (err) => errors.push([method, err.message]);

    component.callMethod("first", 0, [], onError("first"));
    await waitFor(() => requests.length === 1);
    component.callMethod("second", 0, [], onError("second"));
    await wait(20);
    t.is(requests.length, 1);

    requests[0].respond(getResponse(requests[0]));
    await waitFor(() => requests.length === 2);

    t.deepEqual(names(requests[1]), ["second"]);
    t.true(requests[1].body.meta.startsWith("checksum-0:"));
    t.is(errors.length, name.includes("error") ? 1 : 0);

    // The action that waited has its own error callback
    requests[1].respond({ status: 500 });
    await waitFor(() => errors.some(([method]) => method === "second"));

    // And the component can still send
    component.callMethod("third", 0, []);
    await waitFor(() => requests.length === 3);
    t.deepEqual(names(requests[2]), ["third"]);
  });
});

serial("every waiting send gets its callback", async (t) => {
  const { component, requests, $ } = setup();
  const called = [];

  $("a").click();
  await waitFor(() => requests.length === 1);

  ["1", "2"].forEach((value) => {
    component.actionQueue.push({
      type: "syncInput",
      payload: { name: "name", value },
    });
    send(component, (_, forceModelUpdate, err) =>
      called.push([value, forceModelUpdate, err])
    );
  });

  requests[0].respond(ok(requests[0], 1));
  await waitFor(() => requests.length === 2);
  t.deepEqual(called, []);

  requests[1].respond(ok(requests[1], 2, { name: "2" }));
  await waitFor(() => called.length === 2);
  t.deepEqual(called, [
    ["1", false, null],
    ["2", false, null],
  ]);
});

serial("a waiting action stays disabled and loading", async (t) => {
  const { component, requests, $ } = setup();
  const isPending = () => [
    $("b").disabled,
    $("b").classList.contains("loading"),
    !$("spinner").hidden,
  ];

  $("a").click();
  await waitFor(() => requests.length === 1);
  $("b").click();
  await wait(20);
  t.deepEqual(isPending(), [true, true, true]);

  requests[0].respond(ok(requests[0], 1));
  await waitFor(() => requests.length === 2);
  t.deepEqual(isPending(), [true, true, true]);

  requests[1].respond(ok(requests[1], 2));
  await waitFor(() => component.checksum === "checksum-2");
  await wait();
  t.deepEqual(isPending(), [false, false, false]);
});

serial("a waiting action stays disabled and loading after an error", async (t) => {
  const { requests, $ } = setup();

  $("a").click();
  await waitFor(() => requests.length === 1);
  $("b").click();
  await wait(20);

  requests[0].respond({ status: 304 });
  await waitFor(() => requests.length === 2);
  t.true($("b").disabled);
  t.true($("b").classList.contains("loading"));
  t.false($("spinner").hidden);
});

serial("typing during a request is not overwritten", async (t) => {
  const { component, requests, $ } = setup();

  $("a").click();
  await waitFor(() => requests.length === 1);
  type($("name"), "typed");
  type($("deferred"), "later");
  await wait(20);

  requests[0].respond(ok(requests[0], 1, { name: "from the server" }));
  await waitFor(() => requests.length === 2);

  t.is($("name").value, "typed");
  t.true($("name").classList.contains("dirty"));
  t.is($("deferred").value, "later");

  requests[1].respond(ok(requests[1], 2, { name: "typed", deferred: "later" }));
  await waitFor(() => component.checksum === "checksum-2");
  await wait();

  t.is($("name").value, "typed");
  t.false($("name").classList.contains("dirty"));
});

serial("a value that is not sent yet survives an error", async (t) => {
  const { component, requests, $ } = setup();

  component.callMethod("a", 0, [], () => {});
  await waitFor(() => requests.length === 1);
  type($("deferred"), "later");
  requests[0].respond({ status: 500 });
  await waitFor(() => component.currentActionQueue === null);

  $("b").click();
  await waitFor(() => requests.length === 2);
  t.deepEqual(names(requests[1]), ["later", "b"]);
});

serial("discard keeps the actions that are waiting", async (t) => {
  const { requests, $ } = setup();

  $("a").click();
  await waitFor(() => requests.length === 1);
  $("b").click();
  await wait(20);
  type($("deferred"), "discarded");
  $("cancel").click();
  await wait(20);

  requests[0].respond(ok(requests[0], 1));
  await waitFor(() => requests.length === 2);
  requests[1].respond(ok(requests[1], 2));
  await waitFor(() => requests.length === 3);

  t.deepEqual(requests.map(names), [["a"], ["b"], ["cancel"]]);
});

serial("undoing a deferred change keeps the actions that are waiting", async (t) => {
  const { component, requests, $ } = setup();

  $("a").click();
  await waitFor(() => requests.length === 1);
  type($("deferred"), "changed");
  component.actionQueue.push({
    type: "callMethod",
    payload: { name: "after" },
  });
  type($("deferred"), "");

  t.deepEqual(
    component.actionQueue.map((a) => a.payload.name),
    ["after"]
  );
});

serial("polls do not pile up behind a slow request", async (t) => {
  const { component, requests, $ } = setup();
  component.poll = { method: "poll", timing: 5, partials: [] };

  $("a").click();
  await waitFor(() => requests.length === 1);
  component.startPolling(true);
  await wait(50);
  t.is(component.actionQueue.length, 0);

  requests[0].respond(ok(requests[0], 1));
  await waitFor(() => requests.length === 2);
  clearInterval(component.poll.timer);
  t.deepEqual(names(requests[1]), ["poll"]);
});

serial("waiting actions are dropped after a redirect", async (t) => {
  const { component, requests, $ } = setup();

  $("a").click();
  await waitFor(() => requests.length === 1);
  $("b").click();
  await wait(20);
  t.true($("b").disabled);

  requests[0].respond(ok(requests[0], 1, {}, { redirect: { url: "#" } }));
  await waitFor(() => component.currentActionQueue === null);
  await wait(20);

  t.is(requests.length, 1);
  t.false($("b").disabled);

  // The page can still be there, e.g. after a download
  $("a").click();
  await waitFor(() => requests.length === 2);
  t.deepEqual(names(requests[1]), ["a"]);
});

serial("a waiting action keeps the value of a deferred input", async (t) => {
  const { component, requests, $ } = setup();

  $("a").click();
  await waitFor(() => requests.length === 1);
  type($("deferred"), "milk");
  $("b").click();
  await wait(20);
  type($("deferred"), "eggs");

  requests[0].respond(ok(requests[0], 1));
  await waitFor(() => requests.length === 2);
  t.deepEqual(names(requests[1]), ["milk", "b"]);

  requests[1].respond(ok(requests[1], 2, { deferred: "milk" }));
  await waitFor(() => component.checksum === "checksum-2");
  await wait();
  t.is($("deferred").value, "eggs");

  $("a").click();
  await waitFor(() => requests.length === 3);
  t.deepEqual(names(requests[2]), ["eggs", "a"]);
});

serial("a deferred input can be changed back while its change is waiting", async (t) => {
  const { component, requests, $ } = setup();

  $("a").click();
  await waitFor(() => requests.length === 1);
  type($("deferred"), "milk");
  $("b").click();
  await wait(20);

  // Empty is the value in the data, but not the one that is waiting
  type($("deferred"), "");
  t.is(component.getQueuedInput("deferred").payload.value, "");

  // And this is the value that is waiting, so there is nothing to add
  type($("deferred"), "milk");
  t.is(component.actionQueue.length, 2);
});

const LAZY_HTML = HTML.replace("unicorn:model.debounce-1", "unicorn:model.lazy");

/** Queues "abc" for a lazy input behind a request, and then types "abcd" without leaving it. */
async function editAgain({ component, requests, $ }) {
  const { Event } = component.document.defaultView;

  $("a").click();
  await waitFor(() => requests.length === 1);
  $("name").focus();
  $("name").value = "abc";
  $("name").blur();
  await wait(20);
  $("name").focus();
  $("name").value = "abcd";
  $("name").dispatchEvent(new Event("input"));
}

serial("a response does not undo typing in the same component", async (t) => {
  const edited = setup(undefined, LAZY_HTML);
  const { component, requests, $ } = edited;
  await editAgain(edited);

  requests[0].respond(
    ok(requests[0], 1, { name: "server" }, { dom: LAZY_HTML.replace("checksum-0", "checksum-1") })
  );
  await waitFor(() => requests.length === 2);

  t.deepEqual(names(requests[1]), ["abc"]);
  t.is($("name").value, "abcd");
  t.true($("name").classList.contains("dirty"));
});

serial("a response does not change what is queued in an unrelated component", async (t) => {
  const edited = setup(undefined, LAZY_HTML);
  await editAgain(edited);
  edited.$("name").blur();
  edited.$("name").value = "set by a script";
  const other = setup();
  components.edited = edited.component;

  other.$("a").click();
  await waitFor(() => other.requests.length === 1);
  other.requests[0].respond(ok(other.requests[0], 1));
  await waitFor(() => other.component.currentActionQueue === null);

  t.is(edited.$("name").value, "set by a script");
  delete components.edited;
});

const rows = (ids, attributes = () => "") => `
<div unicorn:id="5jypjiyb" unicorn:name="text-inputs" unicorn:meta="checksum-0">
  ${ids
    .map(
      (id) =>
        `<p><button ${attributes(id)} unicorn:click.disable="remove(${id})">${id}</button></p>`
    )
    .join("")}
</div>`;

Object.entries({
  "without keys": () => "",
  "with keys": (id) => `unicorn:key="row-${id}"`,
}).forEach(([name, attributes]) => {
  serial(`the clicked row stays disabled when another is removed, ${name}`, async (t) => {
    const { component, requests } = setup({}, rows([1, 2, 3], attributes));
    const buttons = () => [...component.root.querySelectorAll("button")];
    const disabled = () =>
      buttons()
        .filter((b) => b.disabled)
        .map((b) => b.textContent);

    buttons()[0].click();
    await waitFor(() => requests.length === 1);
    buttons()[1].click();
    await wait(20);
    t.deepEqual(disabled(), ["1", "2"]);

    requests[0].respond(ok(requests[0], 1, {}, { dom: rows([2, 3], attributes) }));
    await waitFor(() => requests.length === 2);
    t.deepEqual(disabled(), ["2"]);

    requests[1].respond(ok(requests[1], 2, {}, { dom: rows([3], attributes) }));
    await waitFor(() => component.currentActionQueue === null);
    t.deepEqual(buttons().map((b) => b.textContent), ["3"]);
    t.deepEqual(disabled(), []);
  });
});

serial("going back ignores the request in flight and what is waiting", async (t) => {
  const { component, requests, $ } = setup();
  const [popstate] = component._windowEventListeners.popstate;

  $("a").click();
  await waitFor(() => requests.length === 1);
  $("b").click();
  type($("deferred"), "edited");
  await wait(20);
  popstate({
    state: {
      unicorn: {
        [component.id]: { data: { name: "previous" }, checksum: "previous" },
      },
    },
  });
  await wait(20);
  t.is(requests.length, 1);

  requests[0].respond(
    ok(requests[0], 1, { name: "next" }, { redirect: { url: "/next", refresh: true } })
  );
  await waitFor(() => requests.length === 2);

  t.deepEqual(component.window.history.urls, []);
  t.deepEqual(names(requests[1]), ["$refresh"]);
  t.deepEqual(requests[1].body.data, { name: "previous" });
  t.true(requests[1].body.meta.startsWith("previous:"));

  // The response of the refresh is not ignored
  requests[1].respond(ok(requests[1], 2));
  await waitFor(() => component.checksum === "checksum-2");
  await waitFor(() => component.currentActionQueue === null);
  t.is(component.data.name, "previous");
});
