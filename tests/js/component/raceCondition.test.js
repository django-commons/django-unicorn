import test from "ava";
import fetchMock from "fetch-mock";
import { getComponent } from "../utils.js";
import { send } from "../../../src/django_unicorn/static/unicorn/js/messageSender.js";

const HTML = `
<input type="hidden" name="csrfmiddlewaretoken" value="asdf">
<div unicorn:id="race-condition-id" unicorn:name="race-condition" unicorn:meta="meta">
    <input unicorn:model='name'></input>
</div>
  `;

const syncInput = (value) => ({
  type: "syncInput",
  payload: { name: "name", value },
});

test.serial("race condition: an older value never replaces a newer one", async (t) => {
  const component = getComponent(HTML, "race-condition-id", "race-condition");
  // The default walker replaces `getAttribute`, so the root can't be found for a second response
  component.walker = () => {};
  const history = [];
  let respondToFirst;

  global.fetch = fetchMock
    .sandbox()
    .postOnce(
      "/test/race-condition",
      new Promise((resolve) => {
        respondToFirst = () =>
          resolve({ data: { name: "a" }, epoch: Date.now() + 1000 });
      })
    )
    .postOnce(
      "/test/race-condition",
      () => ({ data: { name: "ab" }, epoch: Date.now() + 2000 }),
      { overwriteRoutes: false }
    );

  component.actionQueue.push(syncInput("a"));
  send(component, () => history.push(component.data.name));

  component.actionQueue.push(syncInput("ab"));
  const second = new Promise((resolve) => {
    send(component, () => resolve(history.push(component.data.name)));
  });

  respondToFirst();
  await second;

  t.deepEqual(history, ["a", "ab"]);
  t.is(component.data.name, "ab");
});

test.serial("race condition: a response that is older than the last one is ignored", async (t) => {
  const component = getComponent(HTML, "race-condition-id", "race-condition");
  component.data.name = "ab";
  component.latestActionEpoch = 2000;
  global.fetch = fetchMock
    .sandbox()
    .post("/test/race-condition", { data: { name: "a" }, epoch: 1000 });

  component.actionQueue.push(syncInput("a"));
  await send(component);

  t.is(component.data.name, "ab", "Stale response overwrote newer state");
});
