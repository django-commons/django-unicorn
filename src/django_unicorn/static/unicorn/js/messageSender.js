import { components } from "./store.js";
import { $, getCsrfToken, hasValue, isFunction } from "./utils.js";

const hasMethodCall = (actions) => actions.some((a) => a.type === "callMethod");
const hasPartials = (actions) =>
  actions.some((a) => a.partials && a.partials.length > 0);

/**
 * Sends the queued actions to the message endpoint and merges the results into the document.
 *
 * A component has one request in flight at a time, because every request contains the state that
 * the previous response returned. Actions that happen meanwhile wait in `component.actionQueue`.
 *
 * Returns a promise for the request, or nothing if the actions have to wait.
 */
export function send(component, callback) {
  const actions = component.actionQueue.filter((a) => !component.isWaiting(a));

  // Prevent network call when there isn't an action
  if (actions.length === 0) {
    return;
  }

  component.waitingSends.push({ actions, callback });

  if (component.currentActionQueue) {
    return;
  }

  return sendNext(component);
}

/**
 * Takes the actions for the next request out of the queue.
 *
 * Inputs that changed while waiting are sent together. A method call gets its own request, because
 * the server only returns the result (e.g. a redirect) of the last one. Actions with and without
 * partials are not combined, because then only the partials would be updated.
 */
function takeNext(component) {
  const actions = [];
  const callbacks = [];

  while (component.waitingSends.length > 0) {
    const next = component.waitingSends[0];

    if (
      actions.length > 0 &&
      (hasMethodCall(actions) ||
        hasMethodCall(next.actions) ||
        hasPartials(actions) !== hasPartials(next.actions))
    ) {
      break;
    }

    component.waitingSends.shift();
    actions.push(...next.actions);
    callbacks.push(next.callback);
  }

  component.actionQueue = component.actionQueue.filter(
    (a) => !actions.includes(a)
  );

  return { actions, callbacks: callbacks.filter(isFunction) };
}

/**
 * Gets the text input that is being edited, or `null`.
 */
function getFocusedInput(component) {
  const el = component.root.getRootNode().activeElement;

  if (
    !el ||
    typeof el.value !== "string" ||
    ["radio", "checkbox", "select-multiple"].includes(el.type)
  ) {
    return null;
  }

  return { el, value: el.value };
}

/**
 * Allows the component to send again, after any kind of response, and sends what is waiting.
 * @param {Component} component Component that sent the request.
 * @param {[HTMLElement]} mergedEls Elements that the response was merged into.
 * @param {Object} focused The result of `getFocusedInput` before merging.
 */
function finish(component, mergedEls, focused) {
  component.currentActionQueue = null;
  component.lastTriggeringElements = component.lastTriggeringElements.filter(
    (element) => component.getQueuedInput(element.model.name)
  );

  // Merging a response can also update the parents and children of the component
  new Set([component, ...Object.values(components)]).forEach((c) => {
    if (
      c === component ||
      mergedEls.some((el) => el.contains(c.root) || c.root.contains(el))
    ) {
      c.restoreQueuedState(focused);
    }
  });

  if (component.waitingSends.length > 0) {
    sendNext(component);
  }
}

function sendNext(component) {
  const { actions, callbacks } = takeNext(component);

  // Since methods can change the data "behind the scenes", any queue with a callMethod
  // action forces model elements to always be updated
  const forceModelUpdate = hasMethodCall(actions);

  const epoch = Date.now();
  const body = {
    id: component.id,
    data: component.data,
    meta: `${component.checksum}:${component.hash}:${epoch}`,
    actionQueue: actions,
  };

  const headers = {
    Accept: "application/json",
    "X-Requested-With": "XMLHttpRequest",
  };
  headers[component.csrfTokenHeaderName] = getCsrfToken(component);

  // Nothing above this can leave the component blocked if it throws
  component.currentActionQueue = actions;

  const mergedEls = [];
  let focused = null;

  return fetch(component.syncUrl, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
  })
    .then((response) => {
      if (response.ok) {
        return response.json();
      }

      // Revert targeted loading elements, loading states,
      // and dirty states when the response is not ok (includes 304)
      component.loadingEls.forEach((loadingElement) => {
        if (loadingElement.loading.hide) {
          loadingElement.show();
        } else if (loadingElement.loading.show) {
          loadingElement.hide();
        }

        loadingElement.handleLoading(true);
        loadingElement.handleDirty(true);
      });

      // HTTP status code of 304 is `Not Modified`. This null gets caught in the next promise
      // and stops any more processing.
      if (response.status === 304) {
        return null;
      }

      throw Error(
        `Error when getting response: ${response.statusText} (${response.status})`
      );
    })
    .then((responseJson) => {
      focused = getFocusedInput(component);
      component.cleanUpActions();

      if (!responseJson || component.ignoredActionQueue === actions) {
        return;
      }

      let { meta } = responseJson;
      let { epoch } = responseJson;

      if (meta && meta.indexOf(":") > -1) {
        const parts = meta.split(":");

        if (parts.length > 2) {
          epoch = parts[2];
        }
      }

      if (epoch) {
        if (epoch > component.latestActionEpoch) {
          component.latestActionEpoch = epoch;
        } else {
          return;
        }
      }

      if (responseJson.error) {
        if (responseJson.error === "Checksum does not match") {
          // Reset the models if the checksum doesn't match
          callbacks.forEach((callback) => callback([], true, null));
        }

        throw Error(responseJson.error);
      }

      let newLocation = null;

      // Redirect to the specified url if it is set
      // TODO: For turbolinks support look at https://github.com/livewire/livewire/blob/f2ba1977d73429911f81b3f6363ee8f8fea5abff/js/component/index.js#L330-L336
      if (responseJson.redirect) {
        if (responseJson.redirect.url) {
          if (responseJson.redirect.refresh) {
            const { history } = component.window;

            // Going back to the current url restores the data from before this response
            history.replaceState(component.getHistoryState(history.state), "");

            newLocation = responseJson.redirect;
          } else {
            component.window.location.href = responseJson.redirect.url;

            // Prevent anything else from happening if there is a url redirect, e.g. saving again
            // after a double click
            component.dropWaitingActions();
            return;
          }
        } else if (responseJson.redirect.hash) {
          component.window.location.hash = responseJson.redirect.hash;
        }
      }

      // These elements are about to be replaced, so a delayed loading state would never be reverted
      component.loadingEls.forEach((element) => element.cancelDelayedLoading());

      // Remove any unicorn validation messages before trying to merge with morphdom
      component.modelEls.forEach((element) => {
        // Re-initialize element to make sure it is up to date
        element.init();
        element.removeErrors();
        element.handleDirty(true);
      });

      // Revert any separate dirty elements (u:dirty without u:model) that
      // target a model input.  These are not in modelEls so they need to be
      // reset explicitly after the server has synced state.
      component.dirtyEls.forEach((dirtyElement) => {
        dirtyElement.handleDirty(true);
      });

      // Merge the data from the response into the component's data
      Object.keys(responseJson.data || {}).forEach((key) => {
        component.data[key] = responseJson.data[key];
      });

      component.errors = responseJson.errors || {};
      component.return = responseJson.return || {};

      let parent = responseJson.parent || {};
      const rerenderedComponent = responseJson.dom || "";
      const partials = responseJson.partials || [];

      if (meta && meta.indexOf(":") > -1) {
        const parts = meta.split(":");
        component.checksum = parts[0];
        component.hash = parts[1];

        if (parts.length > 2) {
          component.epoch = parts[2];
        }
      } else {
        component.checksum = meta;
        component.hash = responseJson.hash;
      }

      if (newLocation) {
        if (newLocation.title) {
          component.window.document.title = newLocation.title;
        }

        // The new url belongs to the data and checksum from this response
        component.window.history.pushState(
          component.getHistoryState(),
          "",
          newLocation.url
        );
      }

      // Handle poll
      const poll = responseJson.poll || {};

      if (hasValue(poll)) {
        if (component.poll.timer) {
          clearInterval(component.poll.timer);
        }

        if (poll.timing) {
          component.poll.timing = poll.timing;
        }
        if (poll.method) {
          component.poll.method = poll.method;
        }

        component.poll.disable = poll.disable || false;
        component.startPolling();
      }

      // Refresh the parent component if there is one
      while (hasValue(parent) && hasValue(parent.id)) {
        const parentComponent = component.getParentComponent(parent.id);

        if (parentComponent && parentComponent.id === parent.id) {
          // TODO: Handle parent errors?

          if (hasValue(parent.data)) {
            parentComponent.data = parent.data;
          }

          if (parent.dom) {
            parentComponent.morphRoot(parent.dom);
            mergedEls.push(parentComponent.root);

            parentComponent.loadingEls.forEach((loadingElement) => {
              if (loadingElement.loading.hide) {
                loadingElement.show();
              } else if (loadingElement.loading.show) {
                loadingElement.hide();
              }

              loadingElement.handleLoading(true);
              loadingElement.handleDirty(true);
            });
          }

          if (parent.meta) {
            const parentMeta = parent.meta;

            if (parentMeta.indexOf(":") > -1) {
              const parts = parentMeta.split(":");
              parentComponent.checksum = parts[0];
              parentComponent.hash = parts[1];

              if (parts.length > 2) {
                parentComponent.epoch = parts[2];
              }
            } else {
              parentComponent.checksum = parentMeta;
            }

            parentComponent.root.setAttribute(
              "unicorn:meta",
              parentComponent.checksum
            );
          }

          // Set parent component hash
          parentComponent.hash = parent.hash;

          parentComponent.refreshEventListeners();

          // parentComponent.getChildrenComponents().forEach((child) => {
          //   child.init();
          //   child.refreshEventListeners();
          // });
        }
        parent = parent.parent || {};
      }

      if (partials.length > 0) {
        for (let i = 0; i < partials.length; i++) {
          const partial = partials[i];
          let targetDom = null;

          if (partial.key) {
            targetDom = $(`[unicorn\\:key="${partial.key}"]`, component.root);
          } else if (partial.id) {
            targetDom = $(`#${partial.id}`, component.root);
          }

          if (!targetDom && component.root.parentElement) {
            // Go up one parent if the target can't be found
            targetDom = $(
              `[unicorn\\:key="${partial.key}"]`,
              component.root.parentElement
            );
          }

          if (targetDom) {
            component.morph(targetDom, partial.dom);
            mergedEls.push(targetDom);
          }
        }

        if (meta) {
          component.root.setAttribute("unicorn:meta", component.checksum);
        }
      } else if (rerenderedComponent) {
        component.morphRoot(rerenderedComponent);
        mergedEls.push(component.root);
      }

      component.triggerLifecycleEvent("updated");

      try {
        // Re-init to refresh the root and checksum based on the new data
        component.init();
      } catch (err) {
        // No id found error will be thrown here for child components.
        return;
      }

      // Reset all event listeners
      component.refreshEventListeners();

      // Check for visibility elements if the last return value from the method wasn't false
      let reInitVisbility = true;

      component.visibilityEls.forEach((el) => {
        if (
          el.visibility.method === component.return.method &&
          component.return.value === false
        ) {
          reInitVisbility = false;
        }
      });

      if (reInitVisbility) {
        component.initVisibility();
      }

      // Re-add unicorn validation messages from errors
      component.modelEls.forEach((element) => {
        Object.keys(component.errors).forEach((modelName) => {
          if (element.model.name === modelName) {
            const error = component.errors[modelName][0];
            element.addError(error);
          }
        });
      });

      // Call any JavaScript functions from the response
      component.callCalls(responseJson.calls);

      callbacks.forEach((callback) =>
        callback([...component.lastTriggeringElements], forceModelUpdate, null)
      );
    })
    .catch((err) => {
      // Only the actions in this request failed. The ones that are waiting are still sent.
      component.cleanUpActions();

      callbacks.forEach((callback) => callback(null, null, err));
    })
    .finally(() => finish(component, mergedEls, focused));
}
