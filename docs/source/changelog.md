# Changelog

## Unreleased

**Fixes**
- Send one request at a time for each component. An action that happened before the response of the previous one was sent with old data, so it undid the first change, e.g. three quick clicks on a counter ended at 1. Actions now wait for the response and are sent in order. Actions that are waiting, and deferred inputs, are also kept when a request fails. Actions that are waiting are dropped after a redirect, so a double click on a button that saves and redirects only saves once [#862](https://github.com/adamghill/django-unicorn/pull/862).
- Do not overwrite an input that changed during a request [#862](https://github.com/adamghill/django-unicorn/pull/862).
- Restore the component when going back or forward after a [`LocationUpdate`](redirecting.md#locationupdate). It always failed with "Checksum does not match", and so did every action after it until the page was reloaded [#864](https://github.com/adamghill/django-unicorn/pull/864).
- Skip a [poll](polling.md) while the component has a request in flight [#862](https://github.com/adamghill/django-unicorn/pull/862).
- Do not show a [delayed loading state](loading-states.md#delay) after the action is already finished [#862](https://github.com/adamghill/django-unicorn/pull/862).
- Keep other queued actions when a deferred input is changed back to its original value [#862](https://github.com/adamghill/django-unicorn/pull/862).

## 0.71.0

**Breaking changes**
- Python 3.10 is no longer supported because it is end of life. `Unicorn` is now tested with Python 3.11 to 3.14 and Django 5.2 to 6.1 [#854](https://github.com/adamghill/django-unicorn/pull/854).

**Fixes**
- Fix a `RuntimeError` about `ContentType` when `django.contrib.auth` is not in `INSTALLED_APPS`. Since 0.68.0 those sites raised an error when the URLs were loaded [#860](https://github.com/adamghill/django-unicorn/pull/860).
- Use `htmlmin2` instead of `htmlmin` for the `minify` extra. `htmlmin` can't be installed with Python 3.13 or greater. `htmlmin2` is the same code without the `cgi` module, which Python removed [#854](https://github.com/adamghill/django-unicorn/pull/854).
- Copy lists, dictionaries, sets, models and other data objects defined on the component class for each instance when they are in `Meta.exclude` or `Meta.javascript_exclude`. They were still shared, so a change for one visitor was visible to every other visitor [#852](https://github.com/adamghill/django-unicorn/pull/852).
- Run the query of a `QuerySet` that is defined on the component class for every request when it is in `Meta.exclude` or `Meta.javascript_exclude`. The first result was used for every visitor until the process restarted. Other querysets are not affected: they still run once for each component and keep their rows between requests [#853](https://github.com/adamghill/django-unicorn/pull/853).

```{warning}
An application that uses an excluded list, dictionary or set on the component class to share values between visitors on purpose needs to move it to the module instead.
```

**Performance**
- Update the page up to 3 times faster after a response, and initialize components faster. An object was created for every ancestor of every element in a component. Memory that was kept for elements with a `unicorn:key` or `unicorn:model` after every update is also released [#856](https://github.com/adamghill/django-unicorn/pull/856).
- Spend less time on every request and on creating components, e.g. about 25% less for a small component and 40% less for the first render of 50 child components. The undocumented `timed` decorator, which logged to the `profile` logger when `DEBUG` was enabled, is removed, and `Unicorn` no longer depends on `decorator` [#857](https://github.com/adamghill/django-unicorn/pull/857).

## 0.70.0

**Features**
- Add the `django_unicorn.W001` system check, which warns when the cache that stores components is not shared between processes. It only runs with `check --deploy`. A deployment that uses `--fail-level WARNING` needs a shared cache, or `django_unicorn.W001` in `SILENCED_SYSTEM_CHECKS` if there is only one process [#844](https://github.com/adamghill/django-unicorn/pull/844).

**Fixes**
- Include the whole page in the first response of a [direct view](direct-view.md). Since 0.64.0 only the element with `unicorn:view` was returned, so the page did not have a `head` or any scripts [#848](https://github.com/adamghill/django-unicorn/pull/848).
- Call the `updating` and `updated` hooks when a field of a related object that does not exist is changed, e.g. `unicorn:model="model.is_favorite"` in a child component with `model=flavor.favorite`. Since 0.68.0 it raised `is not a valid property name` [#849](https://github.com/adamghill/django-unicorn/pull/849).
- Do not use instances as keys when caching type hints and method arguments. A model whose primary key changed could break every component in the process with a `KeyError`, and the cache kept components in memory [#840](https://github.com/adamghill/django-unicorn/pull/840) by [Fire162](https://github.com/Fire162).

**Documentation**
- Explain how components are [cached](caching.md), how to set up a shared cache without Redis, and how to increase the timeout [#844](https://github.com/adamghill/django-unicorn/pull/844).

## 0.69.0

This is a security release. It keeps component state separate between users and restricts which model fields the browser can change. Upgrading is strongly recommended for all installations.

**Security**
- Create a new component id for every request to a direct view. The id used to be created when the urls were loaded, so every visitor shared the same cached component.
- The `id` argument of the `unicorn` template tag no longer replaces the component's id. Components with the same `id` shared their cached state, even for different users or components.
- Do not store the parent or key of a component on the compiled template, which is shared between requests.
- Copy parsed action arguments, e.g. `filters={}`, so that changing them does not change them for later requests.
- Copy values defined on the component class, e.g. `author = Author()`, for each instance so they are not shared between users.
- Check authentication for the parent component when a child calls `$parent`. A public child could be used to call methods of a parent that requires a login.
- Do not let the browser change primary keys or many-to-many fields of a model, unless they are in the new [`Meta.javascript_writable`](views.md#javascript_writable). Many-to-many fields are saved immediately, so a public `user` property could be used to add the user to a group.
- Models and `QuerySet`s can no longer be replaced with a dictionary or list from the browser.
- `$refresh` no longer saves many-to-many fields.
- Refuse actions with more than one method call, e.g. `rename('a').delete()`. Only the last method was called, so unescaped text in an action could change which method was called.
- Keep attributes with an HTML comment escaped, including when `MINIFY_HTML` is enabled. Text in an attribute inside of a `noscript` element could be used for cross-site scripting.
- Do not let the browser replace methods of a component with a value.
- Do not let the browser directly call the hooks of a property, e.g. `resolved_name` or `updated_book_title`. Hooks are also no longer available in the template context.

```{warning}
Upgrading changes a few behaviours that an application may rely on:

- `unicorn:model` on a many-to-many field or primary key needs the name of the field in `Meta.javascript_writable`.
- The `id` argument of the `unicorn` template tag is no longer used as the `unicorn:id` of the element.
- Actions can't start with `updating_`, `updated_` or `resolved_` followed by the name of a property, because those are hooks.
- `as_view(component_id=...)` is ignored because it would be the same for every visitor.
- Lists, dictionaries and objects defined on the component class are copied for each instance. Changing them on `self` no longer changes the class.
```

**Fixes**
- Call `updating_{property_name}` with the new value when a property is changed from the browser. It was called with the existing value for every request instead, so it could not be used to reject a value.
- Render components with an inline template, e.g. `Meta.template_html`, after they are restored from the cache. Any action on them could raise `ImproperlyConfigured` [#845](https://github.com/adamghill/django-unicorn/pull/845).
- Cache the new template arguments of a child component when its parent renders again [#846](https://github.com/adamghill/django-unicorn/pull/846).
- Do not raise an error when the parent or a child of a component is no longer in the cache [#846](https://github.com/adamghill/django-unicorn/pull/846).

**Performance**
- Cache nested components once per render, instead of caching the whole tree again for every child component [#846](https://github.com/adamghill/django-unicorn/pull/846).

**Removed**
- Remove the experimental `SERIAL` setting which queued requests to the same component. It did not reliably prevent race conditions. The setting is ignored, and a warning is logged if it is still enabled.

## 0.68.0

This is a security release. It hardens how component messages from the browser are handled and fixes several ways a crafted request could reach server-side state it should not. Upgrading is strongly recommended for all installations.

**Security**
- Bind the message checksum to the component's id and name so a checksum from one component can no longer be replayed against another, and resolve component names only to `UnicornView` subclasses so an arbitrary module can no longer be imported through the message endpoint.
- Refuse dotted property names that walk from component data into non-data objects (for example a model's `_meta`, the shared `Meta` class, `response_class`, module globals, or `settings`), closing the class-pollution and property-traversal paths.
- Reject browser writes to `Meta.javascript_exclude` fields, including nested names, and no longer leak a second deeply nested exclusion to the client.
- Escape redirect URLs returned from `mount()` before they are written into the inline `<script>`, preventing JavaScript-string injection.
- Run the `LoginRequiredMiddleware` authentication check before any component lifecycle hook, and recognize subclasses of `LoginRequiredMiddleware`.
- Refuse to call inherited base-class methods (such as `create()`) from the browser while still allowing a component to define its own action of the same name.

```{warning}
Upgrading changes a few behaviours that an application may rely on:

- The checksum now covers the component id and name as well as its data. Pages that were open before the upgrade, or requests served by a mix of old and new servers during a rolling deploy, receive a `Checksum does not match` error until the page is reloaded.
- Sites that use a subclass of `LoginRequiredMiddleware` now return `401` to anonymous users for any component that does not set `Meta.login_not_required = True`. Add that flag to components that are meant to be public.
- Property names that reach into a plain object or a `Form` through dotted notation are now refused rather than followed.
- `Meta.javascript_exclude` given as a string now raises an error; it must be a list, tuple, or set.
- Tests that signed messages with `generate_checksum(data)` must use `generate_component_checksum(data, component_id=..., component_name=...)` (see `tests/views/message/utils.py`).
```

## 0.67.0

**Features**
- Support `LoginRequiredMiddleware` on public components via `Meta.login_not_required` (Django 5.1+).
- Allow Django `Form`/`ModelForm` instances to be passed as template kwargs without serialization or pickling errors.

**Security**
- Validate that the root of a property name is a public attribute before it can be read or written from the browser (CVE-2026-31815).
- Block unsafe JavaScript function calls by default and add deeper security tests.

**Fixes**
- Initialize the `Unicorn` JavaScript namespace correctly and skip `script` tags when finding the root element.
- `self.parent` no longer refers to a stale copy; updating child components via a parent method works again.

## 0.66.1

**Fixes**
- Fix updating child components via a parent method.
- Fix `self.parent` referring to a stale copy of the component.

## 0.66.0

**Features**
- Implement `unicorn:dirty` targeting support.
- Add signals for lifecycle hooks.
- Implement script tag loading from newly added child components.
- Implement popstate support for history navigation.
- Implement a timestamp-based (epoch) tracking mechanism to identify and discard stale responses on the frontend.

**Fixes**
- Surface broken import errors when loading components.
- Handle nested method calls in `parse_call_method_name`.
- Restore float values in nested `tuple[dict]` fields.
- Fix: `u:loading` on child elements no longer disables parent `u:click`.
- Fix: Trigger loading states for actions called via `Unicorn.call()`.
- Fix: Include child component JavaScript calls in response.
- Fix `ValueError` when deserializing `ForeignKey` fields on models loaded outside `mount`.

**Refactors**
- Consolidate component metadata (checksum, hash, epoch) into 'meta' identifier.
- Remove redundant per-component script tags and enable global DOM scanning.

**Documentation**
- Add tutorial documentation covering inputs, actions, and polling.
- Add guide on table structure limitations.
- Clarify Unicorn can be adopted incrementally.
- Add Context Processors and Component Re-rendering section.
- Improve Installation Tutorial and Add Pagination Documentation.

## 0.65.0

- Properly escape single quotes in Unicorn.call() arguments [#773](https://github.com/adamghill/django-unicorn/pull/773) by [JohananOppongAmoateng](https://github.com/JohananOppongAmoateng).
- Automatically initialize components via MutationObserver [#760](https://github.com/adamghill/django-unicorn/pull/760) by [JohananOppongAmoateng](https://github.com/JohananOppongAmoateng).
- Support HTTP redirect from mount() [#767](https://github.com/adamghill/django-unicorn/pull/767) by [JohananOppongAmoateng](https://github.com/JohananOppongAmoateng).
- Fix: `IndexError` when using a custom setter method with $event.target.value by [#761](https://github.com/adamghill/django-unicorn/pull/761) by [JohananOppongAmoateng](https://github.com/JohananOppongAmoateng).
- Fix: correct debounce behavior with delay [#764](https://github.com/adamghill/django-unicorn/pull/764) by [JohananOppongAmoateng](https://github.com/JohananOppongAmoateng).
- Fix: prevent poll from overwriting many-to-many fields [#769](https://github.com/adamghill/django-unicorn/pull/769) by [JohananOppongAmoateng](https://github.com/JohananOppongAmoateng).


## 0.64.0

- Switch to `lxml` instead of `beautifulsoup` for improved HTML parsing performance.
- Add `unicorn:bind` as a synonym for `unicorn:model`.
- Add [`unicorn:loading.delay`](loading-states.md#delay) modifier to prevent loading state from showing for fast actions [#754](https://github.com/adamghill/django-unicorn/pull/754) by [JohananOppongAmoateng](https://github.com/JohananOppongAmoateng).
- Add [action modifier to disable](actions.md#disable) an element while an action is in-flight [#755](https://github.com/adamghill/django-unicorn/pull/755) by [JohananOppongAmoateng](https://github.com/JohananOppongAmoateng).
- Add `Component` base class as an alias for `UnicornView`.
- Fix: Set request on restored component [#753](https://github.com/adamghill/django-unicorn/pull/753).
- Fix: Coerce component key types to handle integer/string comparisons.
- Fix: Handle pickle error for nested components.
- Fix: Support inherited type hints in `get_type_hints` by [#759](https://github.com/adamghill/django-unicorn/pull/759) by [JohananOppongAmoateng](https://github.com/JohananOppongAmoateng).
- Fix: "Multiple root elements" error with `unicorn:view` and `unicorn:poll` [#668](https://github.com/adamghill/django-unicorn/pull/668) by [JohananOppongAmoateng](https://github.com/JohananOppongAmoateng).

## 0.63.0

- Fix: Child components would cause RecursionError when pickling by [igadmile](https://github.com/igadmile) in [#672](https://github.com/adamghill/django-unicorn/pull/672).

## 0.62.0

- Security fix: for CVE-2025-24370 for a class pollution vulnerability (reported by [superboy-zjc](https://github.com/superboy-zjc)).

**Breaking changes**

- Remove support for Python 3.8 and 3.9 because Django 5.0 has dropped support.

## 0.61.0

- Add [`template_html`](views.md#template_html) to specify inline template HTML on the component.
- Add `resolved` method which only fires once even when there are multiple actions, e.g. during a debounce.

## 0.60.0

- Silence warnings about multiple root elements for direct views.
- Handle `force_render` in nested children for direct views [#663](https://github.com/adamghill/django-unicorn/pull/663).
- Handle error when manually refreshing direct views.
- Handle component field type annotations for `dataclasses` and `Pydantic` `BaseModel` [#649](https://github.com/adamghill/django-unicorn/pull/649) by [siliconcow](https://github.com/siliconcow).
- Update `startunicorn` command to prevent spamming users and handle folder creation for nested components [#642](https://github.com/adamghill/django-unicorn/pull/642) by [felipmartins](https://github.com/felipmartins).

**Breaking changes**

- Unparseable `kwarg` argument passed into a component will be considered `None` instead of being converted to a string.

```html
<!-- If `abcde` is not a variable in the template context, it will get set to `name` as `None` whereas before it would get set as 'abcde' -->
{% unicorn 'hello' name=abcde %}
```

## 0.59.0

- Update logic to find components [#655](https://github.com/adamghill/django-unicorn/pull/655) by [jacksund](https://github.com/jacksund).
- Add fallback location to look for components.

## 0.58.1

- Try to prevent type hints from crashing components. [#639](https://github.com/adamghill/django-unicorn/issues/639)

## 0.58.0

This release could not have been made possible without the generous support of https://github.com/winrid and https://github.com/om-proptech. Thank you for sponsoring me and believing in `django-unicorn`! It also includes critical improvements to nested components from https://github.com/imankulov.

- Handle a list of `ValidationError` or just a string instead of requiring a the `dict` version.
- Better support for type annotations for component fields.
- Improved nested component support by [imankulov](https://github.com/imankulov).
- Add [`force_render`](views.md#force_render) and [`$parent`](actions.md#parent).

**Breaking changes**

Child components will not *by default* render the parent component anymore. If this is required for your child component, specify `self.parent.force_render = True` in any action that requires the parent to re-render. This change will reduce network bandwidth and isolates the amount of re-rendering required for nested components.

## 0.57.1

- Fix: Correctly serialize forms that have a a field with a Select widget.

## 0.57.0

- Warn if there is a missing root element.
- Use `unicorn:id` to merge elements with `morphdom`.

## 0.56.1

- Handle Alpine.js being loaded with defer.

## 0.56.0

- Add support for using both Alpine.js and `Unicorn` together in a component ([#597](https://github.com/adamghill/django-unicorn/pull/597) by [imankulov](https://github.com/imankulov)).
- Do not send a 304 if the child has a parent ([#595](https://github.com/adamghill/django-unicorn/pull/595)).
- Prevent sending the child DOM if there is a parent to reduce network payload size.
- More verbose error message when a component can not be loaded ([#453](https://github.com/adamghill/django-unicorn/pull/453) by [nerdoc](https://github.com/nerdoc)).

## 0.55.0

- Support `List`/`list` type annotations for component actions and fields ([#582](https://github.com/adamghill/django-unicorn/pull/582)).
- Fix: calling a method in a parent will have the request available ([#583]https://github.com/adamghill/django-unicorn/pull/583).

**Breaking changes**

- Dropped official support for Python 3.7 because its [end of life was June 27, 2023](https://endoflife.date/python).
- Dropped official support for Django 2.2 because its [end of life was April 1, 2022](https://endoflife.date/django).

## 0.54.0

- Coerce type annotated arguments in an action method to the specified type ([#571](https://github.com/adamghill/django-unicorn/pull/571)).
- Fix: Dictionary fields would sometimes create checksum errors ([#572](https://github.com/adamghill/django-unicorn/pull/572)).

## 0.53.0

- Support passing arguments into a component ([#560](https://github.com/adamghill/django-unicorn/pull/560)).
- Fix the handling of `None` for select elements. ([#563](https://github.com/adamghill/django-unicorn/pull/563)).
- Better handling of `AuthenticationForm` when used in `Component.form_class` ([#552](https://github.com/adamghill/django-unicorn/pull/552)) by [lassebomh](https://github.com/lassebomh).

## v0.52.0

- Use `CSRF_COOKIE_NAME` Django setting ([#545](https://github.com/adamghill/django-unicorn/pull/545)) by [frnidito](https://github.com/frnidito).
- Asterisk wildcard support for targeting loading ([#543](https://github.com/adamghill/django-unicorn/pull/543)) by [regoawt](https://github.com/regoawt).

## v0.51.0

- Fix: remove use of `ByteString` ([#534](https://github.com/adamghill/django-unicorn/pull/534)) by [hauntsaninja](https://github.com/hauntsaninja).
- Fix: Update `loading` on elements other than the current action element ([#512]https://github.com/adamghill/django-unicorn/pull/512) by [bazubii](https://github.com/bazubii)).
- Add new logo and doc changes ([#518](https://github.com/adamghill/django-unicorn/pull/518)) by [dancaron](https://github.com/dancaron).
- Fix: Nested children caching issues ([#511](https://github.com/adamghill/django-unicorn/pull/511)) by [bazubii](https://github.com/bazubii)).
- Fix: Negating a variable for `poll.disable` would not work correctly in some instances.

## v0.50.0

- Support more than 1 level of nested children ([#476](https://github.com/adamghill/django-unicorn/pull/507) by [bazubii](https://github.com/bazubii)).

[All changes since 0.49.2](https://github.com/adamghill/django-unicorn/compare/0.49.2...0.50.0).

## v0.49.2

- Fix: Calling methods with a model typehint would fail after being called multiple times ([#476](https://github.com/adamghill/django-unicorn/pull/476) by [stat1c-void](https://github.com/stat1c-void)).

[All changes since 0.49.1](https://github.com/adamghill/django-unicorn/compare/0.49.1...0.49.2).

## v0.49.1

- Fix: Missing `pp` import in Python 3.7.

[All changes since 0.49.0](https://github.com/adamghill/django-unicorn/compare/0.49.0...0.49.1).

## v0.49.0

- Fix: Handle inherited (i.e. subclassed) models [#459](https://github.com/adamghill/django-unicorn/issues/459).
- Fix: Support abbreviated `u:view` ([#464](https://github.com/adamghill/django-unicorn/pull/464) by [nerdoc](https://github.com/nerdoc)).
- Add version and build date to minified JavaScript for easier debugging.

[All changes since 0.48.0](https://github.com/adamghill/django-unicorn/compare/0.48.0...0.49.0).

## v0.48.0

- Reload JavaScript script elements when a template is re-rendered. Currently only enabled with the [`RELOAD_SCRIPT_ELEMENTS` setting](settings.md/#reload_script_elements).

[All changes since 0.47.0](https://github.com/adamghill/django-unicorn/compare/0.47.0...0.48.0).

## v0.47.0

- Fix: Include stacktrace for `AttributeError` errors.
- Fix: Only call `updated_` and `updating_` component functions once.

[All changes since 0.46.0](https://github.com/adamghill/django-unicorn/compare/0.46.0...0.47.0).

## v0.46.0

- Support for loading nested components from a route that uses a class-based view.
- Better support for children components.

[All changes since 0.45.1](https://github.com/adamghill/django-unicorn/compare/0.45.1...0.46.0).

## v0.45.1

- Fix: Handle JavaScript error that sometimes happens with nested components. [237](https://github.com/adamghill/django-unicorn/issues/237) by [clangley](https://github.com/clangley)

[All changes since 0.45.0](https://github.com/adamghill/django-unicorn/compare/0.45.0...0.45.1).

## v0.45.0

- Add ability to render initial data JavaScript inside the rendered component with [`SCRIPT_LOCATION`](settings.md#script_location) setting

[All changes since 0.44.1](https://github.com/adamghill/django-unicorn/compare/0.44.1...0.45.0).

## v0.44.1

- Fix: Some types of type annotations on a component method would cause an error when it was called [#392](https://github.com/adamghill/django-unicorn/issues/392) by [nerdoc](https://github.com/nerdoc).
- Add `component_id`, `component_name`, `component_key` to the `unicorn` dictionary in the template context [#389](https://github.com/adamghill/django-unicorn/issues/389) by [nerdoc](https://github.com/nerdoc).

[All changes since 0.44.0](https://github.com/adamghill/django-unicorn/compare/0.44.0...0.44.1).

## v0.44.0

- Add support for raising a `ValidationError` from component methods.

[All changes since 0.43.1](https://github.com/adamghill/django-unicorn/compare/0.43.1...0.44.0).

## v0.43.1

- Fix: direct views were not caching the component correctly.

[All changes since 0.43.0](https://github.com/adamghill/django-unicorn/compare/0.43.0...0.43.1).

## v0.43.0

- Defer displaying `messages` when an action method returns a [redirect](messages.md#redirecting).
- Prevent morphing or other changes when redirecting.

[All changes since 0.42.1](https://github.com/adamghill/django-unicorn/compare/0.42.1...0.43.0).

## v0.42.1

- Fix: dictionaries in a component would generate incorrect checksums and trigger a `Checksum does not match` error
- Remove some serializations that was happening unnecessarily on every render.
- Add Python 3.10 and Django 4.0 to test matrix.

[All changes since 0.42.0](https://github.com/adamghill/django-unicorn/compare/0.42.0...0.42.1).

## v0.42.0

- Remove all blank spaces from JSON responses.
- Optional support for [minifying response HTML](settings.md#minify_html) with [`htmlmin`](https://pypi.org/project/htmlmin/).
- Log warning message if the component HTML does not appear to be well-formed (i.e. an element does not have an ending tag). [#342](https://github.com/adamghill/django-unicorn/issues/342) by [liamlawless35](https://github.com/liamlawless35)

**Breaking changes**

- Bump supported Python to >=3.7.

[All changes since 0.41.2](https://github.com/adamghill/django-unicorn/compare/0.41.2...0.42.0).

## v0.41.2

- Fix: Handle excluding a field's attribute when the field is `None`.

[All changes since 0.41.1](https://github.com/adamghill/django-unicorn/compare/0.41.1...0.41.2).

## v0.41.1

- Fix: Handle component classes with a `bool` class attribute and a `form_class` with a `BooleanField`. Reported by [zurtri](https://github.com/zurtri)

[All changes since 0.41.0](https://github.com/adamghill/django-unicorn/compare/0.41.0...0.41.1).

## v0.41.0

- Support using a context variable for a component name. [#314](https://github.com/adamghill/django-unicorn/pull/314) by [robwa](https://github.com/robwa)

[All changes since 0.40.0](https://github.com/adamghill/django-unicorn/compare/0.40.0...0.41.0).

## v0.40.0

- Add [direct view](direct-view.md) so that components can be added directly to urls without being required to be included in a regular Django template.
- Add capability for [`startunicorn`](cli.md#sub-folders) to create components in sub-folders. (#299)[https://github.com/adamghill/django-unicorn/issues/299]

[All changes since 0.39.1](https://github.com/adamghill/django-unicorn/compare/0.39.1...0.40.0).

## v0.39.1

- Prefer `prefetch_related` to reduce database calls for many-to-many fields.

[All changes since 0.39.0](https://github.com/adamghill/django-unicorn/compare/0.39.0...0.39.1).

## v0.39.0

- Explicit error messages when an invalid component field is excluded
- Better support for serializing many-to-many fields which have been prefetched to reduce the number of database calls
- Support excluding many-to-many fields with `javascript_exclude`

[All changes since 0.38.1](https://github.com/adamghill/django-unicorn/compare/0.38.1...0.39.0).

## v0.38.1

- Fix: Allow components to be `pickled` so they can be cached.

[All changes since 0.38.0](https://github.com/adamghill/django-unicorn/compare/0.38.0...0.38.1).

## v0.38.0

- Include request context in component templates.

[All changes since 0.37.2](https://github.com/adamghill/django-unicorn/compare/0.37.2...0.38.0).

## v0.37.2

- Fix: nested field attributes for `javascript_exclude`.

[All changes since 0.37.1](https://github.com/adamghill/django-unicorn/compare/0.37.1...0.37.2).

## v0.37.1

- Support nested field attributes for `javascript_exclude`.

[All changes since 0.37.0](https://github.com/adamghill/django-unicorn/compare/0.37.0...0.37.1).

## v0.37.0

- Revert loading and dirty elements when the server returns a 304 (not modified) or a 500 error.

[All changes since 0.36.1](https://github.com/adamghill/django-unicorn/compare/0.36.1...0.37.0).

## v0.36.1

- More verbose error messages when components can't be loaded ([nerdoc](https://github.com/nerdoc)).
- More complete handling to prevent XSS attacks.

[All changes since 0.36.0](https://github.com/adamghill/django-unicorn/compare/0.36.0...0.36.1).

## v0.36.0

- Security fix: for CVE-2021-42053 to prevent XSS attacks (reported by [Jeffallan](https://github.com/Jeffallan)).

**Breaking changes**

- responses will be HTML encoded going forward (to explicitly opt-in to previous behavior use [safe](views.md#safe))

[All changes since 0.35.3](https://github.com/adamghill/django-unicorn/compare/0.35.3...0.36.0).

## v0.35.3

- Fix: Handle when there are multiple apps sub-directories [273](https://github.com/adamghill/django-unicorn/pull/273) by [apoorvaeternity](https://github.com/apoorvaeternity).

[All changes since 0.35.2](https://github.com/adamghill/django-unicorn/compare/0.35.2...0.35.3).

## v0.35.2

- Fix: Make sure `visible:elements` trigger as expected in more cases.
- Prevent the visible element from continuing to trigger if the visibility element method returns `False`.

[All changes since 0.35.0](https://github.com/adamghill/django-unicorn/compare/0.35.0...0.35.2).

## v0.35.0

- [Trigger](javascript.md#trigger-model-update) an `input` or `blur` event for a model element from JavaScript.
- [Visibility](visibility.md) event with `unicorn:visible` attribute.

**Breaking changes**

- `db_model` Python decorator, `unicorn:db`, `unicorn:field`, `unicorn:pk` template attributes are removed.

[All changes since 0.34.0](https://github.com/adamghill/django-unicorn/compare/0.34.0...0.35.0).

## v0.34.0

- Initial prototype for component template [lifecycle events](templates.md#lifecycle-events).
- Fix: elements after a child component would not get initialized [#262](https://github.com/adamghill/django-unicorn/pull/262) by [joshiggins](https://github.com/joshiggins).
- Fix: cache would fail in some instances [258](https://github.com/adamghill/django-unicorn/issues/258).

[All changes since 0.33.0](https://github.com/adamghill/django-unicorn/compare/0.33.0...0.34.0).

## v0.33.0

- Fix: Allow comments, blank lines, or text at the top of component templates before the root element.

[All changes since 0.32.0](https://github.com/adamghill/django-unicorn/compare/0.32.0...0.33.0).

## v0.32.0

- Add debounce support to actions.

[All changes since 0.31.0](https://github.com/adamghill/django-unicorn/compare/0.31.0...0.32.0).

## v0.31.0

- Move JavaScript static assets into `unicorn` sub-folder
- Determine correct path for installed app passed to `startunicorn` management command
- Call `startapp` management command if app is not already installed

[All changes since 0.30.0](https://github.com/adamghill/django-unicorn/compare/0.30.0...0.31.0).

## v0.30.0

- Look in all `INSTALLED_APPS` for components instead of only in a `unicorn` app [210](https://github.com/adamghill/django-unicorn/issues/210)
- Support `settings.APPS_DIR` which is the default for `django-cookiecutter` instead of just `settings.BASE_DIR` [214](https://github.com/adamghill/django-unicorn/issues/214)

**Breaking changes**

- Require an application name when running the `startunicorn` management command for where the component should be created

[All changes since 0.29.0](https://github.com/adamghill/django-unicorn/compare/0.29.0...0.30.0).

## v0.29.0

- Sanitize initial JSON to prevent XSS

[All changes since 0.28.0](https://github.com/adamghill/django-unicorn/compare/0.28.0...0.29.0).

## v0.28.0

- Re-fire poll method when tab/window comes back into focus after losing visibility (https://github.com/adamghill/django-unicorn/pull/202 by [frbor](https://github.com/frbor))

[All changes since 0.27.2](https://github.com/adamghill/django-unicorn/compare/0.27.2...0.28.0).

## v0.27.2

- Fix bug with relationship fields on a Django model

[All changes since 0.27.1](https://github.com/adamghill/django-unicorn/compare/0.27.1...0.27.2).

## v0.27.1

- Fix some issues with many-to-many fields on a Django model

[All changes since 0.27.0](https://github.com/adamghill/django-unicorn/compare/0.27.0...0.27.1).

## v0.27.0

- Many-to-many fields on a Django model are now supported
- Multiple partial targets

[All changes since 0.26.0](https://github.com/adamghill/django-unicorn/compare/0.26.0...0.27.0).

## v0.26.0

- Completely redesigned and much improved support for [Django models and QuerySets](django-models.md).
- Fix the `startunicorn` command and add some ascii art.

[All changes since 0.25.0](https://github.com/adamghill/django-unicorn/compare/0.25.0...0.26.0).

## v0.25.0

- Support calling functions in JavaScript modules.
- Fix: use `unicorn:db` without a `unicorn:model` in the same element.

[All changes since 0.24.0](https://github.com/adamghill/django-unicorn/compare/0.24.0...0.25.0).

## v0.24.0

- Support custom CSRF headers set with [CSRF_HEADER_NAME](https://docs.djangoproject.com/en/stable/ref/settings.md#csrf-header-name) setting.

[All changes since 0.23.0](https://github.com/adamghill/django-unicorn/compare/0.23.0...0.24.0).

## v0.23.0

- Performance enhancement that returns a 304 HTTP status code when an action happens, but the content doesn't change.
- Add [`unicorn:ignore`](https://www.django-unicorn/docs/templates/#ignore-elements) attribute to prevent an element from being morphed (useful when using `Unicorn` with libraries like `Select2` that change the DOM).
- Add support for passing arguments to [`Unicorn.call`](actions.md#calling-methods).
- Bug fix when attempting to cache component views that utilize the `db_model` decorator.

[All changes since 0.22.0](https://github.com/adamghill/django-unicorn/compare/0.22.0...0.23.0).

## v0.22.0

- Use Django cache for storing component state when available
- Add support for Django 2.2.x

[All changes since 0.21.2](https://github.com/adamghill/django-unicorn/compare/0.21.2...0.22.0).

## v0.21.2

- Add backported `dataclasses` for Python 3.6. ([@frbor](https://github.com/frbor))

[All changes since 0.21.0](https://github.com/adamghill/django-unicorn/compare/0.21.0...0.21.2).

## v0.21.0

- Bug fix: Prevent disabled polls from firing at all.
- Support [`Decimal` field type](views.md#class-variables).
- Support [`dataclass` field type](views.md#class-variables).
- Use [type hints](views.md#class-variable-type-hints) to cast fields to primitive Python types if possible.

[All changes since 0.20.0](https://github.com/adamghill/django-unicorn/compare/0.20.0...0.21.0).

## v0.20.0

- Add ability to exclude component view properties from JavaScript to reduce the amount of data initially rendered to the page with [`javascript_exclude`](views.md#javascript_exclude).
- Add [`complete`](views.md#complete), [`rendered`](views.md#renderedhtml), [`parent_rendered`](views.md#parent_renderedhtml) component hooks.
- Call [JavaScript functions](javascript.md) from a component view's method.

[All changes since 0.19.0](https://github.com/adamghill/django-unicorn/compare/0.19.0...0.20.0).

## v0.19.0

- Re-implemented how action method parsing is done to remove all edge cases when passing arguments to component view methods. ([@frbor](https://github.com/frbor)).
- Add support for passing kwargs to component view methods.

[All changes since 0.18.1](https://github.com/adamghill/django-unicorn/compare/0.18.1...0.19.0).

## v0.18.1

- Fix regression where component kwargs were getting lost (<a href="https://github.com/adamghill/django-unicorn/issues/140">#140</a>, <a href="https://github.com/adamghill/django-unicorn/issues/141">#141</a>)
- Fix <code>startunicorn</code> management command (<a href="https://github.com/adamghill/django-unicorn/issues/142">#142</a>)

[All changes since 0.18.0](https://github.com/adamghill/django-unicorn/compare/0.18.0...0.18.1).

## v0.18.0

- Only send updated data back in the response to reduce network latency.
- Experimental support for queuing up requests to alleviate race conditions when functions take a long time to process.
- Bug fix: prevent race condition where an instantiated component class would be inadvertently re-used for component views that are slow to render
- Bug fix: use the correct component name to call a [component method from "outside" the component](actions.md#calling-methods).
- Deprecated: `DJANGO_UNICORN` setting has been renamed to `UNICORN`.

[All changes since 0.17.2](https://github.com/adamghill/django-unicorn/compare/0.17.2...0.18.0).

## v0.17.2

- Don't send the parent context in the response for child components that specify a partial update.
- Add support for element models to specify a partial update.
- Add support for polls to specify a partial update.
- Handle `date`, `time`, `timespan` when passed as arguments from JavaScript.
- Render child component template's JavaScript initialization with the parent's as opposed to inserting a new script tag after the child component is rendered.
- Bug fix: prevent an error when rendering a Django model with a date-related field, but a string value.

[All changes since 0.17.1](https://github.com/adamghill/django-unicorn/compare/0.17.1...0.17.2).

## v0.17.1

- Remove stray print statement.
- Fix bug where child components would sometimes lose their action events.

[All changes since 0.17.0](https://github.com/adamghill/django-unicorn/compare/0.17.0...0.17.1).

## v0.17.0

- Target DOM changes from an action to only a portion of the DOM with [partial updates](partial-updates.md).

[All changes since 0.16.1](https://github.com/adamghill/django-unicorn/compare/0.16.1...0.17.0).

## v0.16.1

- Remove debounce from action methods to reduce any perceived lag.

[All changes since 0.16.0](https://github.com/adamghill/django-unicorn/compare/0.16.0...0.16.1).

## v0.16.0

- [Dirty states](dirty-states.md) for when there is a change that hasn't been synced yet.
- Add support for setting [multiple classes for loading states](loading-states.md#class).
- Attempt to handle when the component gets out of sync with an invalid checksum error.
- Performance tweaks when there isn't a change to a model or dbModel with lazy or defer modifiers.

[All changes since 0.15.1](https://github.com/adamghill/django-unicorn/compare/0.15.1...0.16.0).

## v0.15.1

- Fix bug where a component name has a dash in its name

[All changes since 0.15.1](https://github.com/adamghill/django-unicorn/compare/0.15.0...0.15.1).

## v0.15.0

- Add support for [child components](child-components.md)
- Add [discard](actions.md#discard) action modifier
- Add support for referring to components in a folder structure
- Remove restriction that component templates must start with a div
- Remove restriction that component root can't also have `unicorn:model` or `unicorn:action`

[All changes since 0.15.0](https://github.com/adamghill/django-unicorn/compare/0.14.1...0.15.0).

## v0.14.1

- Prevent the currently focused model element from updating after the AJAX request finishes ([#100](https://github.com/adamghill/django-unicorn/issues/100)).

[All changes since 0.14.0](https://github.com/adamghill/django-unicorn/compare/0.14.0...0.14.1).

## v0.14.0

- [Disable poll](polling.md#disable-poll) with a component field
- Dynamically change polling options with [PollUpdate](polling.md#pollupdate)
- Basic support for [`pydantic`](https://pydantic-docs.helpmanual.io) models

[All changes since 0.13.0](https://github.com/adamghill/django-unicorn/compare/0.13.0...0.14.0).

## v0.13.0

- [Component key](components.md#component-key) to allow disambiguation of components of the same name
- [`$returnValue`](actions.md#returnvalue) special argument
- Get the last action method's [return value](actions.md#return-values)

[All changes since 0.12.0](https://github.com/adamghill/django-unicorn/compare/0.12.0...0.13.0).

## v0.12.0

- [Redirect](redirecting.md) from action method in component

[All changes since 0.11.2](https://github.com/adamghill/django-unicorn/compare/0.11.2...0.12.0).

## v0.11.2

- Fix encoding issue with default component template on Windows ([#91](https://github.com/adamghill/django-unicorn/issues/91))
- Fix circular import when creating the component ([#92](https://github.com/adamghill/django-unicorn/issues/92))

[All changes since 0.11.0](https://github.com/adamghill/django-unicorn/compare/0.11.0...0.11.2).

## v0.11.0

- [`$toggle`](actions.md#toggle) special method.
- Support nested properties when using the [set shortcut](actions.md#set-shortcut).
- Fix action string arguments that would get spaces removed inadvertently.

**Breaking changes**

- All existing special methods now start with a `$` to signify they are magical. Therefore, `refresh` is now [`$refresh`](actions.md#refresh), `reset` is now [`$reset`](actions.md#reset), and `validate` is now [`$validate`](actions.md#validate).

[All changes since 0.10.1](https://github.com/adamghill/django-unicorn/compare/0.10.1...0.11.0).

## v0.10.1

- Use LRU cache for constructed components to prevent ever-expanding memory.
- Loosen `beautifulsoup4` version requirement.
- Fix bug to handle floats so that they don't lose precision when serialized to JSON.
- Fix bug to handle related models (ForeignKeys, OneToOne, etc) fields in Django models.

[All changes since 0.10.0](https://github.com/adamghill/django-unicorn/compare/0.10.0...0.10.1).

## v0.10.0

- Add support for [passing kwargs](components.md#pass-data-to-a-component) into the component on the template
- Provide access to the [current request](views.md#request) in the component's methods

[All changes since 0.9.4](https://github.com/adamghill/django-unicorn/compare/0.9.4...0.10.0).

## v0.9.4

- Fix: Prevent Django `CharField` form field from stripping whitespaces when used for validation.
- Fix: Handle edge case that would generate a null exception.
- Fix: Only change loading state when an action method gets called, not on every event fire.

[All changes since 0.9.1](https://github.com/adamghill/django-unicorn/compare/0.9.1...0.9.3).

## v0.9.3

- Handle child elements triggering an event which should be handled by a parent unicorn element.

[All changes since 0.9.1](https://github.com/adamghill/django-unicorn/compare/0.9.1...0.9.3).

## v0.9.1

- Fix: certain actions weren't triggering model values to get set correctly

[All changes since 0.9.0](https://github.com/adamghill/django-unicorn/compare/0.9.0...0.9.1).

## v0.9.0

- [Loading states](loading-states.md) for improved UX.
- `$event` [special argument](actions.md#events) for `actions`.
- `u` [unicorn attribute](templates.md#unicorn-attributes).
- `APPS` [setting](settings.md#apps) for determing where to look for components.
- Add support for parent elements for non-db models.
- Fix: Handle if `Meta` doesn't exist for db models.

[All changes since 0.8.0](https://github.com/adamghill/django-unicorn/compare/0.8.0...0.9.0).

## v0.8.0

- Add much more elaborate support for dealing with [Django models](django-models.md).

[All changes since 0.7.1](https://github.com/adamghill/django-unicorn/compare/0.7.1...0.8.0).

## v0.7.1

- Fix bug where multiple actions would trigger multiple payloads.
- Handle lazy models that are children of an action model better.

[All changes since 0.7.0](https://github.com/adamghill/django-unicorn/compare/0.7.0...0.7.1).

## v0.7.0

- Parse [action method arguments](actions.md#passing-arguments) as basic Python objects
- [Stop and prevent modifiers](actions.md#modifiers) on actions
- [Defer modifier](templates.md#defer) on model
- Support for multiple actions on the same element
- Django setting for whether the JavaScript is [minified](settings.md#minified)

**Breaking changes**

- Remove unused `unicorn_styles` template tag
- Use dash for poll timing instead of dot

[All changes since 0.6.5](https://github.com/adamghill/django-unicorn/compare/0.6.5...0.7.0).

## v0.6.5

- Attempt to get the CSRF token from the cookie first before looking at the CSRF token.

[All changes since 0.6.4](https://github.com/adamghill/django-unicorn/compare/0.6.4...0.6.5).

## v0.6.4

- Fix bug where lazy models weren't sending values before an action was called
- Add `is_valid` method to component to more easily check if a component has validation errors.
- Better error message if the CSRF token is not available.

[All changes since 0.6.3](https://github.com/adamghill/django-unicorn/compare/0.6.3...0.6.4).

## v0.6.3

- Fix bug where model elements weren't getting updated values when an action was being called during the same component update.
- Fix bug where some action event listeners were duplicated.

[All changes since 0.6.2](https://github.com/adamghill/django-unicorn/compare/0.6.2...0.6.3).

## v0.6.2

- More robust fix for de-duping multiple actions.
- Fix bug where conditionally added actions didn't get an event listener.

[All changes since 0.6.1](https://github.com/adamghill/django-unicorn/compare/0.6.1...0.6.2).

## v0.6.1

- Fix model sync getting lost when there is an action ([issue 39](https://github.com/adamghill/django-unicorn/issues/39)).
- Small fix for validations.

[All changes since 0.6.0](https://github.com/adamghill/django-unicorn/compare/0.6.0...0.6.1).

## v0.6.0

- [Realtime validation](validation.md) of a Unicorn model.
- [Polling](polling.md) for component updates.
- [More component hooks](views.md)

[All changes since 0.5.0](https://github.com/adamghill/django-unicorn/compare/0.5.0...0.6.0).

## v0.5.0

- [Call](actions.md#calling-methods) component method from JavaScript.
- Support classes, dictionaries, Django Models, (read-only) Django QuerySets properties on a component.
- [Debounce](templates.md#debounce) modifier to change how fast changes are sent to the backend from `unicorn:model`.
- [Lazy](templates.md#lazy) modifier to listen for `blur` instead of `input` on `unicorn:model`.
- Better support for `textarea` HTML element.

[All changes since 0.4.0](https://github.com/adamghill/django-unicorn/compare/0.4.0...0.5.0).

## v0.4.0

- [Set shortcut](actions.md#set-shortcut) for setting properties.
- Listen for any valid event, not just `click`.
- Better handling for model updates when element ids aren't unique.

[All changes since 0.3.0](https://github.com/adamghill/django-unicorn/compare/0.3.0...0.4.0).

## v0.3.0

- Add [mount hook](views.md#mount).
- Add [reset](actions.md#reset) action.
- Remove lag when typing fast in a text input and overall improved performance.
- Better error handling for exceptional cases.

[All changes since 0.2.3](https://github.com/adamghill/django-unicorn/compare/0.2.3...0.3.0).

## v0.2.3

- Fix for creating default folders when running `startunicorn`.

[All changes since 0.2.2](https://github.com/adamghill/django-unicorn/compare/0.2.2...0.2.3).

## v0.2.2

- Set default `template_name` if it's missing in component.

[All changes since 0.2.1](https://github.com/adamghill/django-unicorn/compare/0.2.1...0.2.2).

## v0.2.1

- Fix `startunicorn` Django management command.

[All changes since 0.2.0](https://github.com/adamghill/django-unicorn/compare/0.2.0...0.2.1).

## v0.2.0

- Switch from `Component` class to `UnicornView` to follow the conventions of class-based views.
- [Investigate using class-based view instead of the custom Component class](https://github.com/adamghill/django-unicorn/issues/4)

[All changes since 0.1.1](https://github.com/adamghill/django-unicorn/compare/0.1.1...0.2.0).

## v0.1.1

- Fix package readme and repository link.

[All changes since 0.1.0](https://github.com/adamghill/django-unicorn/compare/0.1.0...0.1.1).

## v0.1.0

- Initial version with basic functionality.
