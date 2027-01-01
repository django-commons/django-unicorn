import { debounce } from "./delayers.js";
import { Element } from "./element.js";
import {
  addActionEventListener,
  addModelEventListener,
  handleDirty,
  handleLoading,
} from "./eventListeners.js";
import { components, lifecycleEvents } from "./store.js";
import { send } from "./messageSender.js";
import {
  $,
  hasUnicornAttribute,
  hasValue,
  isEmpty,
  isFunction,
  walk,
  FilterSkipNested,
} from "./utils.js";

/**
 * Encapsulate component.
 */
export class Component {
  constructor(args) {
    this.id = args.id;
    this.name = args.name;
    this.key = args.key;
    this.messageUrl = args.messageUrl;
    this.csrfTokenHeaderName = args.csrfTokenHeaderName;
    this.csrfTokenCookieName = args.csrfTokenCookieName;
    this.hash = args.hash;
    this.data = args.data || {};
    this.syncUrl = `${this.messageUrl}/${this.name}`;

    this.document = args.document || document;
    this.walker = args.walker || walk;
    this.window = args.window || window;
    this.morpher = args.morpher;

    this.root = undefined;
    this.modelEls = [];
    this.loadingEls = [];
    this.keyEls = [];
    this.visibilityEls = [];
    this.errors = {};
    this.return = {};
    this.poll = {};

    // Actions that are not sent yet
    this.actionQueue = [];
    // Calls to `send` that wait for the current request: the actions (also in `actionQueue`) and the callback
    this.waitingSends = [];
    // Actions in the current request, or `null` if there isn't one
    this.currentActionQueue = null;
    // The value of `currentActionQueue` for a request with a response that should not be merged
    this.ignoredActionQueue = null;
    // What was changed on the page for an action until there is a response
    this.actionStates = [];
    this.lastTriggeringElements = [];

    this.actionEvents = {};
    this.attachedEventTypes = [];
    // Elements which already have a model event listener. Weak so that removed elements are not kept in memory.
    this.attachedModelEls = new WeakSet();

    this.init();
    this.initHistoryState();
    this.refreshEventListeners();
    this.initVisibility();
    this.initPolling();

    // epoch is the time in milliseconds when the packet was created
    this.latestActionEpoch = 0;

    this.callCalls(args.calls);
  }

  /**
   * Initializes the Component.
   */
  init() {
    this.root = $(`[unicorn\\:id="${this.id}"]`, this.document);

    if (!this.root) {
      throw Error("No id found");
    }

    this.refreshMeta();
  }

  /**
   * Gets the children components of the current component.
   */
  getChildrenComponents() {
    const elements = [];

    this.walker(this.root, (el) => {
      if (el.isSameNode(this.root)) {
        // Skip the component root element
        return;
      }

      const componentId = el.getAttribute("unicorn:id");

      if (componentId) {
        const childComponent = components[componentId] || null;

        if (childComponent) {
          elements.push(childComponent);
        }
      }
    });

    return elements;
  }

  /**
   * Gets the parent component of the current component.
   * @param {int} parentComponentId Parent component id.
   */
  getParentComponent(parentComponentId) {
    if (typeof parentComponentId !== "undefined") {
      return components[parentComponentId] || null;
    }

    let currentEl = this.root;
    let parentComponent = null;

    while (!parentComponent && currentEl.parentElement !== null) {
      currentEl = currentEl.parentElement;
      const componentId = currentEl.getAttribute("unicorn:id");

      if (componentId) {
        parentComponent = components[componentId] || null;
      }
    }

    return parentComponent;
  }

  /**
   * Call JavaScript functions on the `window`.
   * @param {Array} calls A list of objects that specify the methods to call.
   *
   * `calls`: [{"fn": "Unicorn.someFunctionName"},]
   * `calls`: [{"fn": "Unicorn.someFunctionName", args: ["world"]},]
   *
   * Returns:
   * Array of results for each method call.
   */
  callCalls(calls) {
    // Deny-list of dangerous global function roots that should never be called
    const BLOCKED_ROOTS = new Set([
      "eval", "Function", "setTimeout", "setInterval",
      "location", "navigate", "open",
      "document", "fetch", "XMLHttpRequest", "importScripts",
    ]);

    calls = calls || [];
    const results = [];

    calls.forEach((call) => {
      let functionName = call.fn;
      const rootName = call.fn.split(".")[0];

      // Block dangerous global function calls
      if (BLOCKED_ROOTS.has(rootName)) {
        console.warn(`Unicorn: blocked call to '${call.fn}'`);
        return;
      }

      let module = this.window;

      call.fn.split(".").forEach((obj, idx) => {
        // only traverse down modules to the first dot, because the last portion is the function name
        if (idx < call.fn.split(".").length - 1) {
          module = module[obj];
          // account for the period when slicing
          functionName = functionName.slice(obj.length + 1);
        }
      });

      if (call.args) {
        results.push(module[functionName](...call.args));
      } else {
        results.push(module[functionName]());
      }
    });

    return results;
  }

  /**
   * Sets event listeners on unicorn elements.
   */
  refreshEventListeners() {
    this.actionEvents = {};
    this.modelEls = [];
    this.loadingEls = [];
    this.dirtyEls = [];
    this.keyEls = [];
    this.visibilityEls = [];

    try {
      this.walker(
        this.root,
        (el) => {
          if (el.isSameNode(this.root)) {
            // Skip the component root element
            return;
          }

          if (!hasUnicornAttribute(el)) {
            return;
          }

          const element = new Element(el);

          if (element.isUnicorn) {
            if (hasValue(element.model)) {
              if (!this.attachedModelEls.has(el)) {
                this.attachedModelEls.add(el);
                addModelEventListener(this, element);

                // If a model is lazy, also add an event listener for input for dirty states
                if (element.model.isLazy) {
                  // This input event for isLazy will be stopped after dirty is checked when the event fires
                  addModelEventListener(this, element, "input");
                }
              }

              this.modelEls.push(element);
            } else if (hasValue(element.loading)) {
              this.loadingEls.push(element);

              // Hide loading elements that are shown when an action happens
              if (element.loading.show) {
                element.hide();
              }
            }

            // Collect elements that carry u:dirty but no u:model so that
            // handleDirty() can apply/revert their state when a targeted
            // model input changes.  An element can be in both dirtyEls and
            // loadingEls if it has both attributes.
            if (!hasValue(element.model) && hasValue(element.dirty)) {
              this.dirtyEls.push(element);
            }

            if (hasValue(element.key)) {
              this.keyEls.push(element);
            }

            if (hasValue(element.visibility)) {
              this.visibilityEls.push(element);
            }

            element.actions.forEach((action) => {
              if (this.actionEvents[action.eventType]) {
                this.actionEvents[action.eventType].push({ action, element });
              } else {
                this.actionEvents[action.eventType] = [{ action, element }];

                if (
                  !this.attachedEventTypes.some((et) => et === action.eventType)
                ) {
                  this.attachedEventTypes.push(action.eventType);
                  addActionEventListener(this, action.eventType);
                  element.events.push(action.eventType);
                }
              }
            });
          }
        },
        FilterSkipNested
      );
    } catch (err) {
      // nothing
    }
  }

  /**
   * Whether the action waits for the current request to finish. Other actions in the queue are
   * not ready to be sent, e.g. because they are debounced or deferred.
   */
  isWaiting(action) {
    return this.waitingSends.some(({ actions }) => actions.includes(action));
  }

  /**
   * Gets the queued change for a model, or `undefined` if everything is sent.
   * @param {String} name Name of the model.
   * @param {Function} filter Only look at the actions that this returns `true` for. Optional.
   */
  getQueuedInput(name, filter = () => true) {
    return this.actionQueue
      .filter((a) => a.type === "syncInput" && a.payload.name === name)
      .filter(filter)
      .pop();
  }

  /**
   * Removes the actions that are waiting for the current request to finish.
   */
  dropWaitingActions() {
    this.actionQueue = this.actionQueue.filter((a) => !this.isWaiting(a));
    this.waitingSends = [];
    this.cleanUpActions();
  }

  /**
   * Shows that an action is queued or sent: disables the element and shows loading states.
   * @param {Object} action Action in the queue.
   * @param {Element} targetElement Element that triggered the action. Can be `null`.
   * @param {Object} elementAction Action of the element, e.g. its name and if it disables. Optional.
   */
  showAction(action, targetElement, elementAction) {
    const state = {
      action,
      targetElement,
      name: elementAction?.name,
      isDisable: !!elementAction?.isDisable,
    };
    this.actionStates.push(state);
    this.applyActionState(state);
  }

  applyActionState({ targetElement, isDisable }) {
    if (targetElement && isDisable) {
      targetElement.el.disabled = true;
    }

    handleLoading(this, targetElement);
  }

  /**
   * Finds the element that triggered an action after a response is merged. Elements without an id
   * or key are reused by position, so the same DOM element can now belong to e.g. another row.
   * Returns `null` if it can't be found.
   */
  findActionElement({ targetElement, name }) {
    if (!targetElement) {
      return null;
    }

    const actionEvents = Object.values(this.actionEvents).flat();
    const sameId = actionEvents.find(({ element }) =>
      element.isSameId(targetElement)
    );

    if (sameId) {
      return sameId.element;
    }

    const sameName = actionEvents.filter(({ action }) => action.name === name);
    const found =
      sameName.find(({ element }) => element.isSame(targetElement)) ||
      (sameName.length === 1 && sameName[0]);

    return found ? found.element : null;
  }

  /**
   * Cleans up after the actions that are not in the queue anymore.
   */
  cleanUpActions() {
    const isQueued = ({ action }) => this.actionQueue.includes(action);

    this.actionStates
      .filter((state) => !isQueued(state))
      .forEach(({ targetElement, isDisable }) => {
        if (targetElement) {
          if (isDisable) {
            targetElement.el.disabled = false;
          }

          targetElement.cancelDelayedLoading();
        }
      });

    this.actionStates = this.actionStates.filter(isQueued);
  }

  /**
   * Restores what belongs to actions that are still in the queue, because merging a response
   * resets the whole component.
   * @param {Object} focused The focused input before merging: its `el` and `value`. Optional.
   */
  restoreQueuedState(focused) {
    if (this.actionQueue.length === 0) {
      return;
    }

    this.actionStates
      .filter(({ action }) => this.actionQueue.includes(action))
      .forEach((state) => {
        if (state.targetElement) {
          state.targetElement.cancelDelayedLoading();
          state.targetElement = this.findActionElement(state);
        }

        this.applyActionState(state);
      });

    this.modelEls.forEach((element) => {
      const queuedInput = this.getQueuedInput(element.model.name);

      if (queuedInput) {
        this.setValue(element);

        // It can be edited after the change was queued, e.g. a lazy model that is focused again
        if (
          focused &&
          element.isSameEl(focused.el) &&
          element.getValue() !== focused.value
        ) {
          element.setValue(focused.value);
        }

        if (this.data[element.model.name] !== element.getValue()) {
          element.handleDirty();
          handleDirty(this, element);
        }
      }
    });
  }

  /**
   * Calls the method for a particular component. Returns the queued action.
   */
  callMethod(methodName, debounceTime, partials, errCallback) {
    const action = {
      type: "callMethod",
      payload: { name: methodName },
      partials,
    };
    this.actionQueue.push(action);

    // Debounce timeout defaults to 0 in element.js to remove any perceived lag, but can be overridden
    this.queueMessage(debounceTime, (triggeringElements, _, err) => {
      if (err && isFunction(errCallback)) {
        errCallback(err);
      } else if (err) {
        console.error(err);
      } else {
        // Can hard-code `forceModelUpdate` to `true` since it is always required for
        // `callMethod` actions
        this.setModelValues(triggeringElements, true, true);
      }
    });

    return action;
  }

  /**
   * Initializes `visible` elements.
   */
  initVisibility() {
    if (
      typeof window !== "undefined" &&
      "IntersectionObserver" in window &&
      "IntersectionObserverEntry" in window &&
      "intersectionRatio" in window.IntersectionObserverEntry.prototype
    ) {
      this.visibilityEls.forEach((element) => {
        const observer = new IntersectionObserver(
          (entries) => {
            const entry = entries[0];

            if (entry.isIntersecting) {
              this.callMethod(
                element.visibility.method,
                element.visibility.debounceTime,
                element.partials,
                (err) => {
                  if (err) {
                    console.error(err);
                  }
                }
              );
            }
          },
          { threshold: [element.visibility.threshold] }
        );

        observer.observe(element.el);
      });
    }
  }

  /**
   * Handles poll errors.
   * @param {Error} err Error.
   */
  handlePollError(err) {
    if (err) {
      console.error(err);
    } else if (this.poll.timer) {
      clearInterval(this.poll.timer);
    }
  }

  /**
   * Check to see if the poll is disabled.
   */
  isPollEnabled() {
    if (!this.poll.disable) {
      if (hasValue(this.poll.disableData)) {
        if (this.poll.disableData.startsWith("!")) {
          // Manually negate this and re-negate it after the check
          this.poll.disableData = this.poll.disableData.slice(1);

          if (this.data[this.poll.disableData]) {
            this.poll.disableData = `!${this.poll.disableData}`;

            return true;
          }

          this.poll.disableData = `!${this.poll.disableData}`;
        } else if (!this.data[this.poll.disableData]) {
          return true;
        }
      } else {
        return true;
      }
    }

    return false;
  }

  /**
   * Sets up polling if it is defined on the component's root.
   */
  initPolling() {
    const rootElement = new Element(this.root);

    if (rootElement.isUnicorn && hasValue(rootElement.poll)) {
      this.poll = rootElement.poll;
      this.poll.timer = null;

      this.document.addEventListener(
        "visibilitychange",
        () => {
          if (this.document.hidden) {
            if (this.poll.timer) {
              clearInterval(this.poll.timer);
            }
          } else {
            // Call the poll method once the tab is visible again
            this.startPolling(true);
          }
        },
        false
      );

      this.poll.partials = rootElement.partials;

      // Call the method once before the timer starts
      this.startPolling(true);
    }
  }

  /**
   * Gets the state for a history entry, so that `restoreHistoryState` can go back to the current data.
   * The data is only accepted by the server with the checksum that belongs to it.
   * @param {Object} state Existing state of the entry, which can be from other components or libraries. Optional.
   */
  getHistoryState(state) {
    return {
      ...state,
      unicorn: {
        ...state?.unicorn,
        [this.id]: { data: this.data, checksum: this.checksum },
      },
    };
  }

  /**
   * Restores the data of a history entry, and renders the component with it.
   */
  restoreHistoryState({ data, checksum }) {
    // What is queued or in flight belongs to the page that the user left
    this.actionQueue = [];
    this.dropWaitingActions();
    this.ignoredActionQueue = this.currentActionQueue;

    // Copied, because `history.state` is the same object
    this.data = JSON.parse(JSON.stringify(data));
    this.checksum = checksum;
    // `hash` is not restored, because it belongs to the HTML that is still on the page

    this.callMethod("$refresh", 0, null, (err) => {
      if (err) {
        console.error(err);
      }
    });
  }

  /**
   * Listens for browser `popstate` events (Back/Forward navigation) and restores the component
   * state that was stored in the history entry by a `LocationUpdate`.
   */
  initHistoryState() {
    this.window.addEventListener("popstate", (event) => {
      const state = event.state?.unicorn?.[this.id];

      if (state) {
        this.restoreHistoryState(state);
      }
    });
  }

  /**
   * Calls the poll method, unless a request is in flight. Otherwise polls would pile up behind a slow request.
   */
  callPollMethod() {
    if (this.isPollEnabled() && !this.currentActionQueue) {
      this.callMethod(
        this.poll.method,
        0,
        this.poll.partials,
        this.handlePollError
      );
    }
  }

  /**
   * Starts polling and handles stopping the polling if there is an error.
   */
  startPolling(fireImmediately) {
    if (fireImmediately) {
      this.callPollMethod();
    }

    this.poll.timer = setInterval(
      () => this.callPollMethod(),
      this.poll.timing
    );
  }

  /**
   * Refresh the meta.
   */
  refreshMeta() {
    const meta = this.root.getAttribute("unicorn:meta");

    if (meta && meta.indexOf(":") > -1) {
      const parts = meta.split(":");
      this.checksum = parts[0];

      if (parts.length > 1) {
        this.hash = parts[1];
      }

      if (parts.length > 2) {
        this.epoch = parts[2];
      }
    } else {
      this.checksum = meta;
    }
  }

  /**
   * Sets the value of an element. Tries to deal with HTML weirdnesses.
   *
   * The value comes from `component.data`, unless there is a newer one that is not sent yet.
   * @param {Element} element Element to set value to.
   */
  setValue(element) {
    if (isEmpty(element.model)) {
      // Don't try to set the value if there isn't a model on the element
      return;
    }

    const queuedInput = this.getQueuedInput(element.model.name);

    if (queuedInput) {
      // A list is from a `select` with multiple options, which merging doesn't change
      // and setting the same value can remove text that isn't valid yet, e.g. "-" in a number input
      const { value } = queuedInput.payload;

      if (
        !Array.isArray(value) &&
        (element.el.type === "radio" || element.getValue() !== value)
      ) {
        element.setValue(value);
      }

      return;
    }

    this.setNestedValue(element, element.model.name, this.data);
  }

  /**
   * Sets an element value dealing with potential nested values
   * @param {Element} element Element to set values on
   * @param {String} name Name of the property
   * @param {Object} data Data to get values from
   */
  // eslint-disable-next-line class-methods-use-this
  setNestedValue(element, name, data) {
    const namePieces = name.split(".");
    // Get local version of data in case have to traverse into a nested property
    let _data = data;

    for (let i = 0; i < namePieces.length; i++) {
      const namePiece = namePieces[i];

      if (_data == null) {
        return;
      }

      if (Object.prototype.hasOwnProperty.call(_data, namePiece)) {
        if (i === namePieces.length - 1) {
          element.setValue(_data[namePiece]);
        } else {
          _data = _data[namePiece];
        }
      }
    }
  }

  /**
   * Sets all model values.
   * @param {[Element]} triggeringElements The elements that triggered the event.
   */
  setModelValues(triggeringElements, forceModelUpdates, updateParents) {
    triggeringElements = triggeringElements || [];
    forceModelUpdates = forceModelUpdates || false;
    updateParents = updateParents || false;

    let lastTriggeringElement = null;

    // Focus on the last element which triggered the update.
    // Prevents validation errors from stealing focus.
    if (triggeringElements.length > 0) {
      let elementFocused = false;
      lastTriggeringElement = triggeringElements.slice(-1)[0];

      if (
        hasValue(lastTriggeringElement) &&
        hasValue(lastTriggeringElement.model) &&
        !lastTriggeringElement.model.isLazy
      ) {
        ["id", "key"].forEach((attr) => {
          this.modelEls.forEach((element) => {
            if (!elementFocused) {
              if (
                lastTriggeringElement[attr] &&
                lastTriggeringElement[attr] === element[attr]
              ) {
                element.focus();
                elementFocused = true;
              }
            }
          });
        });
      }
    }

    this.modelEls.forEach((element) => {
      if (
        forceModelUpdates ||
        !lastTriggeringElement ||
        !lastTriggeringElement.isSame(element)
      ) {
        this.setValue(element);
      }
    });

    // Re-set model values for all children
    this.getChildrenComponents().forEach((childComponent) => {
      childComponent.setModelValues(
        triggeringElements,
        forceModelUpdates,
        false
      );
    });

    if (updateParents) {
      const parent = this.getParentComponent();

      if (parent) {
        parent.setModelValues(
          triggeringElements,
          forceModelUpdates,
          updateParents
        );
      }
    }
  }

  /**
   * Queues the `messageSender.send` call.
   */
  queueMessage(debounceTime, callback) {
    if (this.debounceTimer) {
      clearTimeout(this.debounceTimer);
    }

    if (debounceTime === -1) {
      debounceTime = 250;
    }

    this.debounceTimer = setTimeout(() => {
      send(this, callback);
      this.debounceTimer = null;
    }, debounceTime);
  }

  /**
   * Triggers the event's callback if it is defined.
   * @param {String} eventName The event name to trigger. Current options: "updated".
   */
  triggerLifecycleEvent(eventName) {
    if (eventName in lifecycleEvents) {
      lifecycleEvents[eventName].forEach((cb) => cb(this));
    }
  }

  /**
   * Manually trigger a model's `input` or `blur` event to force a component update.
   *
   * Useful when setting an element's value manually which won't trigger the correct event to fire.
   * @param {String} key Key of the element.
   */
  trigger(key) {
    this.modelEls.forEach((element) => {
      if (element.key === key) {
        const eventType = element.model.isLazy ? "blur" : "input";
        element.el.dispatchEvent(new Event(eventType));
      }
    });
  }

  /**
   * Replace the target DOM with the rerendered component.
   *
   * The function updates the DOM, and updates the Unicorn component store by deleting
   * components that were removed, and adding new components.
   */
  morph(targetDom, rerenderedComponent) {
    if (!rerenderedComponent) {
      return;
    }

    // Helper function that returns an array of nodes with an attribute unicorn:id
    const findUnicorns = () => [
      ...targetDom.querySelectorAll("[unicorn\\:id]"),
    ];

    // Find component IDs before morphing
    const componentIdsBeforeMorph = new Set(
      findUnicorns().map((el) => el.getAttribute("unicorn:id"))
    );

    // Morph
    this.morpher.morph(targetDom, rerenderedComponent);

    // Find all component IDs after morphing
    const componentIdsAfterMorph = new Set(
      findUnicorns().map((el) => el.getAttribute("unicorn:id"))
    );

    // Delete components that were removed
    const removedComponentIds = [...componentIdsBeforeMorph].filter(
      (id) => !componentIdsAfterMorph.has(id)
    );
    removedComponentIds.forEach((id) => {
      Unicorn.deleteComponent(id);
    });

    // Execute script tags in newly added child components.
    // Browsers do not execute scripts that are added to the DOM via morphdom's
    // internal diffing process (scripts created via innerHTML are not executed
    // when inserted into the document). Replacing each script element with a
    // freshly-created one forces the browser to fetch/run it, matching the
    // expected behaviour when a conditionally-rendered child component first
    // appears in the DOM.
    //
    // This step is skipped when RELOAD_SCRIPT_ELEMENTS is enabled on the
    // morpher, because morphdom's own onNodeAdded hook already handles script
    // execution in that case and running it here too would cause each script
    // to execute twice.
    if (!this.morpher.options?.RELOAD_SCRIPT_ELEMENTS) {
      const newComponentIds = [...componentIdsAfterMorph].filter(
        (id) => !componentIdsBeforeMorph.has(id)
      );

      newComponentIds.forEach((id) => {
        const componentEl = targetDom.querySelector(`[unicorn\\:id="${id}"]`);

        if (componentEl) {
          const ownerDocument = componentEl.ownerDocument;

          componentEl.querySelectorAll("script").forEach((script) => {
            // Skip scripts that belong to a nested child component of this
            // component — those are handled when that nested component's own
            // id is processed in this loop.
            let ancestor = script.parentElement;
            while (ancestor && ancestor !== componentEl) {
              if (ancestor.hasAttribute("unicorn:id")) {
                return;
              }
              ancestor = ancestor.parentElement;
            }

            const newScript = ownerDocument.createElement("script");

            [...script.attributes].forEach((attr) => {
              newScript.setAttribute(attr.nodeName, attr.nodeValue);
            });

            newScript.innerHTML = script.innerHTML;
            script.replaceWith(newScript);
          });
        }
      });
    }

    // Populate Unicorn with new components
    findUnicorns().forEach((el) => {
      Unicorn.insertComponentFromDom(el);
    });
  }

  morphRoot(rerenderedComponent) {
    this.morph(this.root, rerenderedComponent);
  }
}
