import test from "ava";
import { getComponent } from "../utils.js";

const html = `
<input type="hidden" name="csrfmiddlewaretoken" value="asdf">
<div unicorn:id="5jypjiyb" unicorn:name="text-inputs" unicorn:meta="GXzew3Km">
    <input unicorn:model='name'></input>
    <button unicorn:click='test()'><span id="clicker">Click</span></button>
</div>
`;

test("popstate listener is registered on window", (t) => {
    const component = getComponent(html);

    // The initHistoryState() call should have registered a popstate listener
    t.truthy(component._windowEventListeners["popstate"]);
    t.is(component._windowEventListeners["popstate"].length, 1);
});

test("popstate ignores events with no unicorn state", (t) => {
    const component = getComponent(html);

    // Fire a popstate event with no state — should not trigger any refresh
    const listeners = component._windowEventListeners["popstate"];
    t.truthy(listeners);

    // actionQueue should be empty before and after
    t.is(component.actionQueue.length, 0);

    listeners[0]({ state: null });
    t.is(component.actionQueue.length, 0);
});

test("popstate ignores events with non-matching component id", (t) => {
    const component = getComponent(html);
    const listeners = component._windowEventListeners["popstate"];

    t.is(component.actionQueue.length, 0);

    // Fire with a different componentId — should be ignored
    listeners[0]({
        state: {
            unicorn: {
                "different-id": {
                    data: { name: "OldValue" },
                    checksum: "old",
                },
            },
        },
    });

    t.is(component.actionQueue.length, 0);
});

test("popstate restores data and triggers refresh for matching component", (t) => {
    const component = getComponent(html);
    const listeners = component._windowEventListeners["popstate"];

    // Spy on callMethod so we can verify $refresh is called without needing
    // a working HTTP endpoint
    const calledMethods = [];
    component.callMethod = (methodName) => {
        calledMethods.push(methodName);
    };

    const previousData = { name: "PreviousName" };

    // Fire popstate with a matching componentId and stored previous state
    listeners[0]({
        state: {
            unicorn: {
                [component.id]: { data: previousData, checksum: "previous" },
            },
        },
    });

    // The stored data is only valid with its own checksum, and the history entry should not change with it
    t.deepEqual(component.data, previousData);
    t.not(component.data, previousData);
    t.is(component.checksum, "previous");

    // $refresh should have been called to trigger a server re-render
    t.is(calledMethods.length, 1);
    t.is(calledMethods[0], "$refresh");
});

test("history state keeps the state of other components and libraries", (t) => {
    const component = getComponent(html);
    const other = { data: {}, checksum: "other" };

    t.deepEqual(component.getHistoryState({ library: 1, unicorn: { other } }), {
        library: 1,
        unicorn: {
            other,
            [component.id]: { data: component.data, checksum: component.checksum },
        },
    });
    t.deepEqual(Object.keys(component.getHistoryState(null)), ["unicorn"]);
});
