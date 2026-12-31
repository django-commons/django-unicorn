# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/django-commons/django-unicorn/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                                                   |    Stmts |     Miss |   Branch |   BrPart |   Cover |   Missing |
|----------------------------------------------------------------------- | -------: | -------: | -------: | -------: | ------: | --------: |
| conftest.py                                                            |       21 |        2 |        4 |        2 |     84% |    82, 92 |
| example/apps/\_\_init\_\_.py                                           |        0 |        0 |        0 |        0 |    100% |           |
| example/apps/main/\_\_init\_\_.py                                      |        0 |        0 |        0 |        0 |    100% |           |
| example/books/\_\_init\_\_.py                                          |        1 |        0 |        0 |        0 |    100% |           |
| example/books/apps.py                                                  |        3 |        0 |        0 |        0 |    100% |           |
| example/books/models.py                                                |        9 |        0 |        0 |        0 |    100% |           |
| example/coffee/\_\_init\_\_.py                                         |        1 |        0 |        0 |        0 |    100% |           |
| example/coffee/apps.py                                                 |        3 |        0 |        0 |        0 |    100% |           |
| example/coffee/models.py                                               |       26 |        0 |        0 |        0 |    100% |           |
| src/django\_unicorn/\_\_init\_\_.py                                    |        0 |        0 |        0 |        0 |    100% |           |
| src/django\_unicorn/apps.py                                            |        6 |        0 |        0 |        0 |    100% |           |
| src/django\_unicorn/cacher.py                                          |      163 |        1 |       72 |        2 |     99% |67, 246-\>243 |
| src/django\_unicorn/call\_method\_parser.py                            |       94 |        0 |       30 |        1 |     99% |   33-\>51 |
| src/django\_unicorn/checks.py                                          |       15 |        0 |        2 |        0 |    100% |           |
| src/django\_unicorn/components/\_\_init\_\_.py                         |        5 |        0 |        0 |        0 |    100% |           |
| src/django\_unicorn/components/fields.py                               |        3 |        1 |        0 |        0 |     67% |         7 |
| src/django\_unicorn/components/mixins.py                               |        7 |        1 |        2 |        1 |     78% |        15 |
| src/django\_unicorn/components/unicorn\_template\_response.py          |      138 |       10 |       54 |        7 |     91% |96, 111, 115, 142-144, 162, 236, 242, 251-252, 267-\>269, 301-\>304 |
| src/django\_unicorn/components/unicorn\_view.py                        |      575 |       25 |      260 |       17 |     94% |118-\>121, 285-286, 318, 321-\>exit, 324, 327, 334-\>339, 336-\>335, 341-\>339, 428-429, 551-\>557, 565-\>568, 678-\>677, 724-725, 753, 781-790, 795, 852-\>855, 875-876, 935-\>930, 938-940, 1027, 1135 |
| src/django\_unicorn/components/updaters.py                             |       18 |        0 |        0 |        0 |    100% |           |
| src/django\_unicorn/errors.py                                          |       26 |        0 |        0 |        0 |    100% |           |
| src/django\_unicorn/management/commands/startunicorn.py                |      102 |        8 |       36 |        7 |     89% |40-41, 80, 99, 102, 117, 129, 173-\>177, 187 |
| src/django\_unicorn/property\_access.py                                |      157 |       12 |       92 |        6 |     93% |24-25, 57, 63, 142-143, 166-168, 189-\>178, 243, 267, 280-\>272, 283-285 |
| src/django\_unicorn/serializer.py                                      |      213 |       15 |      120 |        8 |     92% |31-32, 59-\>63, 84, 140-\>136, 180-182, 218, 247-251, 278-284, 336-\>exit, 465-\>464 |
| src/django\_unicorn/settings.py                                        |       44 |        7 |       12 |        3 |     82% |25-\>28, 48-52, 55, 79-84 |
| src/django\_unicorn/signals.py                                         |       13 |        0 |        0 |        0 |    100% |           |
| src/django\_unicorn/templatetags/\_\_init\_\_.py                       |        0 |        0 |        0 |        0 |    100% |           |
| src/django\_unicorn/templatetags/unicorn.py                            |      125 |        8 |       46 |        4 |     93% |26-\>29, 43, 50-51, 121, 128-131, 147-\>154, 184-\>187 |
| src/django\_unicorn/typer.py                                           |      184 |       36 |       98 |       11 |     78% |9-10, 21-24, 39-49, 104-106, 110-113, 118-119, 142-\>150, 157-159, 163-\>170, 192-193, 223-\>230, 245-246, 255, 300-307, 311-\>317, 313-\>317, 318, 337-\>336 |
| src/django\_unicorn/typing.py                                          |        5 |        0 |        0 |        0 |    100% |           |
| src/django\_unicorn/urls.py                                            |        4 |        0 |        0 |        0 |    100% |           |
| src/django\_unicorn/utils.py                                           |       98 |        9 |       34 |        6 |     89% |57-\>60, 63-\>67, 109, 126-130, 202-\>201, 205-208 |
| src/django\_unicorn/views/\_\_init\_\_.py                              |       41 |        3 |        2 |        0 |     93% |      9-12 |
| src/django\_unicorn/views/action.py                                    |       46 |        6 |        2 |        0 |     88% |22, 34, 47, 54, 61, 75 |
| src/django\_unicorn/views/action\_parsers/\_\_init\_\_.py              |        0 |        0 |        0 |        0 |    100% |           |
| src/django\_unicorn/views/action\_parsers/call\_method.py              |      139 |       12 |       64 |        8 |     89% |6-7, 29-34, 44, 53-\>59, 95, 125, 205, 220-\>194, 233-\>194, 255 |
| src/django\_unicorn/views/action\_parsers/sync\_input.py               |       13 |        0 |        4 |        0 |    100% |           |
| src/django\_unicorn/views/action\_parsers/utils.py                     |       85 |        1 |       52 |        1 |     99% |       170 |
| src/django\_unicorn/views/authentication.py                            |       28 |        3 |       12 |        1 |     90% | 21, 25-27 |
| src/django\_unicorn/views/message.py                                   |      135 |       21 |       58 |        9 |     81% |66, 69, 72, 126-134, 155, 182, 188-190, 193-195, 205-\>179, 223-224, 230-231 |
| src/django\_unicorn/views/objects.py                                   |      101 |       55 |       40 |        0 |     41% |19-22, 25, 29-35, 44-90, 93, 105-116, 170-173 |
| src/django\_unicorn/views/request.py                                   |       69 |        4 |       34 |        5 |     91% |44, 48, 63-\>66, 66-\>69, 95, 98 |
| src/django\_unicorn/views/response.py                                  |       91 |        4 |       38 |        6 |     92% |99, 155-\>208, 163-\>168, 176, 191, 211 |
| src/django\_unicorn/views/utils.py                                     |       85 |        5 |       48 |        5 |     92% |18-19, 63-\>66, 77-\>exit, 94, 98-100, 144-\>149, 145-\>144 |
| tests/\_\_init\_\_.py                                                  |        0 |        0 |        0 |        0 |    100% |           |
| tests/benchmarks/\_\_init\_\_.py                                       |        0 |        0 |        0 |        0 |    100% |           |
| tests/benchmarks/serializer/\_\_init\_\_.py                            |        0 |        0 |        0 |        0 |    100% |           |
| tests/benchmarks/serializer/test\_dumps.py                             |       53 |       19 |        0 |        0 |     64% |48-53, 57-79, 83-88, 92-118 |
| tests/call\_method\_parser/test\_parse\_args.py                        |       96 |        0 |        0 |        0 |    100% |           |
| tests/call\_method\_parser/test\_parse\_call\_method\_name.py          |       68 |        0 |        0 |        0 |    100% |           |
| tests/call\_method\_parser/test\_parse\_kwarg.py                       |       44 |        0 |        0 |        0 |    100% |           |
| tests/components/test\_attribute\_escaping.py                          |       28 |        0 |        2 |        0 |    100% |           |
| tests/components/test\_class\_attributes.py                            |       70 |        1 |        0 |        0 |     99% |        31 |
| tests/components/test\_component.py                                    |      292 |        0 |        0 |        0 |    100% |           |
| tests/components/test\_convert\_to\_dash\_case.py                      |        5 |        0 |        0 |        0 |    100% |           |
| tests/components/test\_convert\_to\_pascal\_case.py                    |        5 |        0 |        0 |        0 |    100% |           |
| tests/components/test\_convert\_to\_snake\_case.py                     |        5 |        0 |        0 |        0 |    100% |           |
| tests/components/test\_create.py                                       |       13 |        0 |        0 |        0 |    100% |           |
| tests/components/test\_direct\_view.py                                 |       68 |        0 |        2 |        0 |    100% |           |
| tests/components/test\_excluded\_class\_attributes.py                  |       68 |        0 |        0 |        0 |    100% |           |
| tests/components/test\_excluded\_querysets.py                          |       72 |        0 |        0 |        0 |    100% |           |
| tests/components/test\_get\_locations.py                               |       74 |        0 |        4 |        2 |     97% |15-\>19, 21-\>exit |
| tests/components/test\_is\_html\_well\_formed.py                       |       37 |        0 |        0 |        0 |    100% |           |
| tests/components/test\_issue\_236.py                                   |       32 |        0 |        2 |        1 |     97% | 32-\>exit |
| tests/components/test\_issue\_650.py                                   |       27 |        0 |        0 |        0 |    100% |           |
| tests/components/test\_issue\_668\_repro.py                            |       14 |        2 |        0 |        0 |     86% |     18-19 |
| tests/components/test\_mount\_redirect.py                              |       32 |        0 |        0 |        0 |    100% |           |
| tests/components/test\_mount\_redirect\_xss.py                         |       19 |        0 |        0 |        0 |    100% |           |
| tests/components/test\_typer\_inheritance.py                           |       12 |        1 |        2 |        1 |     86% |        27 |
| tests/components/test\_unicorn\_template\_response.py                  |       58 |        0 |        0 |        0 |    100% |           |
| tests/components/test\_unicorn\_template\_response\_recursion.py       |       30 |        0 |        2 |        1 |     97% |   54-\>57 |
| tests/integration/conftest.py                                          |       29 |       17 |        6 |        0 |     34% |10-14, 23, 29, 40-57 |
| tests/integration/test\_example.py                                     |      171 |      128 |        0 |        0 |     25% |40-44, 48-52, 58-60, 63-69, 72-76, 79-83, 86-89, 92-94, 97-101, 106-112, 115-129, 134-138, 141-145, 148-152, 158-160, 163-167, 170-173, 176-180, 184-190, 194-201, 206-219, 222-230, 233-238, 242-248, 252-258, 263-269, 272-277, 281-291 |
| tests/management/\_\_init\_\_.py                                       |        0 |        0 |        0 |        0 |    100% |           |
| tests/management/commands/\_\_init\_\_.py                              |        0 |        0 |        0 |        0 |    100% |           |
| tests/management/commands/startunicorn/\_\_init\_\_.py                 |        0 |        0 |        0 |        0 |    100% |           |
| tests/management/commands/startunicorn/test\_handle.py                 |      130 |        0 |        0 |        0 |    100% |           |
| tests/security/test\_comprehensive\_security.py                        |      107 |        0 |       10 |        0 |    100% |           |
| tests/security/test\_pickle\_vulnerability.py                          |       43 |        0 |        0 |        0 |    100% |           |
| tests/serializer/test\_dumps.py                                        |      340 |        0 |        0 |        0 |    100% |           |
| tests/serializer/test\_exclude\_field\_attributes.py                   |       24 |        0 |        0 |        0 |    100% |           |
| tests/serializer/test\_model\_value.py                                 |       32 |        0 |        0 |        0 |    100% |           |
| tests/templatetags/test\_unicorn.py                                    |       15 |        0 |        0 |        0 |    100% |           |
| tests/templatetags/test\_unicorn\_render.py                            |      275 |        0 |        8 |        4 |     99% |52-\>exit, 61-\>exit, 70-\>exit, 79-\>exit |
| tests/templatetags/test\_unicorn\_scripts.py                           |       30 |        0 |        0 |        0 |    100% |           |
| tests/test\_cacher.py                                                  |      169 |        4 |       10 |        0 |     98% |134, 137, 256, 288 |
| tests/test\_checks.py                                                  |       52 |        0 |        0 |        0 |    100% |           |
| tests/test\_model\_lifecycle.py                                        |       64 |        0 |        0 |        0 |    100% |           |
| tests/test\_request\_cost.py                                           |       58 |        0 |        4 |        0 |    100% |           |
| tests/test\_settings.py                                                |       40 |        0 |        4 |        2 |     95% |50-\>53, 71-\>exit |
| tests/test\_signals.py                                                 |      109 |        0 |        0 |        0 |    100% |           |
| tests/test\_typer.py                                                   |      159 |        3 |        2 |        0 |     98% |18, 27, 59 |
| tests/test\_utils.py                                                   |       60 |        2 |        0 |        0 |     97% |    52, 63 |
| tests/urls.py                                                          |        8 |        0 |        0 |        0 |    100% |           |
| tests/views/action\_parsers/\_\_init\_\_.py                            |        0 |        0 |        0 |        0 |    100% |           |
| tests/views/action\_parsers/call\_method/\_\_init\_\_.py               |        0 |        0 |        0 |        0 |    100% |           |
| tests/views/action\_parsers/call\_method/test\_call\_method\_name.py   |      147 |        1 |        4 |        0 |     99% |        68 |
| tests/views/action\_parsers/test\_security.py                          |       77 |        0 |        0 |        0 |    100% |           |
| tests/views/action\_parsers/utils/\_\_init\_\_.py                      |        0 |        0 |        0 |        0 |    100% |           |
| tests/views/action\_parsers/utils/test\_set\_property\_value.py        |       88 |        0 |        0 |        0 |    100% |           |
| tests/views/action\_parsers/utils/test\_set\_property\_value\_empty.py |       40 |        0 |        0 |        0 |    100% |           |
| tests/views/fake\_components.py                                        |      131 |        5 |        4 |        2 |     95% |94, 121, 137, 174, 183 |
| tests/views/fake\_components\_with\_broken\_import.py                  |        4 |        3 |        0 |        0 |     25% |       3-7 |
| tests/views/message/test\_call\_method.py                              |      180 |        0 |        2 |        0 |    100% |           |
| tests/views/message/test\_calls.py                                     |       91 |        0 |       12 |        3 |     97% |111-\>110, 160-\>159, 178-\>177 |
| tests/views/message/test\_child\_state\_propagation.py                 |       65 |        1 |        8 |        1 |     97% |36-\>35, 40 |
| tests/views/message/test\_get\_property\_value.py                      |       18 |        0 |        0 |        0 |    100% |           |
| tests/views/message/test\_hash.py                                      |      115 |        0 |        0 |        0 |    100% |           |
| tests/views/message/test\_inline\_template.py                          |       31 |        0 |        2 |        0 |    100% |           |
| tests/views/message/test\_login\_required.py                           |      120 |        9 |        6 |        1 |     92% |29-30, 47, 107-108, 137-138, 155-156, 183-\>exit |
| tests/views/message/test\_message.py                                   |       83 |        0 |        0 |        0 |    100% |           |
| tests/views/message/test\_nested\_cache.py                             |      118 |        0 |        2 |        0 |    100% |           |
| tests/views/message/test\_nested\_cache\_isolation.py                  |       57 |        0 |        2 |        0 |    100% |           |
| tests/views/message/test\_nested\_method\_call.py                      |       25 |        0 |        0 |        0 |    100% |           |
| tests/views/message/test\_serial\_setting.py                           |       16 |        0 |        2 |        0 |    100% |           |
| tests/views/message/test\_set\_property.py                             |       39 |        0 |        0 |        0 |    100% |           |
| tests/views/message/test\_sync\_input.py                               |       13 |        0 |        0 |        0 |    100% |           |
| tests/views/message/test\_target.py                                    |       73 |        0 |        2 |        1 |     99% |   50-\>53 |
| tests/views/message/test\_toggle.py                                    |       20 |        0 |        0 |        0 |    100% |           |
| tests/views/message/test\_type\_hints.py                               |       48 |        0 |        0 |        0 |    100% |           |
| tests/views/message/test\_updating\_hook.py                            |       35 |        0 |        2 |        0 |    100% |           |
| tests/views/message/utils.py                                           |       23 |        0 |        8 |        0 |    100% |           |
| tests/views/test\_authentication.py                                    |        6 |        0 |        0 |        0 |    100% |           |
| tests/views/test\_fk\_loading.py                                       |       30 |        2 |        4 |        2 |     88% |    20, 68 |
| tests/views/test\_is\_component\_field\_model\_or\_unicorn\_field.py   |       21 |        0 |        0 |        0 |    100% |           |
| tests/views/test\_m2m\_overwriting.py                                  |       28 |        1 |        4 |        2 |     91% |14, 18-\>exit |
| tests/views/test\_process\_component\_request.py                       |       24 |        0 |        0 |        0 |    100% |           |
| tests/views/test\_security\_chained\_calls.py                          |       31 |        1 |        0 |        0 |     97% |        22 |
| tests/views/test\_security\_component\_identity.py                     |       53 |        1 |        0 |        0 |     98% |        32 |
| tests/views/test\_security\_deep.py                                    |      323 |        6 |       20 |        1 |     98% |50, 53, 57, 73, 81, 84, 482-\>exit |
| tests/views/test\_security\_javascript\_exclude.py                     |       70 |        1 |        0 |        0 |     99% |        40 |
| tests/views/test\_security\_javascript\_writable.py                    |      124 |        1 |        0 |        0 |     99% |        46 |
| tests/views/test\_security\_methods.py                                 |       72 |        3 |        2 |        0 |     96% |21, 25, 29 |
| tests/views/test\_security\_property\_access.py                        |      125 |        2 |        0 |        0 |     98% |    34, 46 |
| tests/views/test\_security\_shared\_arguments.py                       |       40 |        0 |        2 |        0 |    100% |           |
| tests/views/test\_security\_shared\_components.py                      |       79 |        0 |        0 |        0 |    100% |           |
| tests/views/test\_unicorn\_dict.py                                     |       15 |        0 |        0 |        0 |    100% |           |
| tests/views/test\_unicorn\_field.py                                    |       22 |        0 |        0 |        0 |    100% |           |
| tests/views/test\_unicorn\_model.py                                    |       15 |        0 |        0 |        0 |    100% |           |
| tests/views/test\_unicorn\_set\_property\_value.py                     |       38 |        0 |        0 |        0 |    100% |           |
| tests/views/test\_unicorn\_view\_init.py                               |       36 |        0 |        0 |        0 |    100% |           |
| tests/views/test\_unit\_views.py                                       |       66 |        0 |        0 |        0 |    100% |           |
| tests/views/test\_utils\_set\_property\_fk.py                          |       38 |        0 |        0 |        0 |    100% |           |
| tests/views/utils/\_\_init\_\_.py                                      |        0 |        0 |        0 |        0 |    100% |           |
| tests/views/utils/test\_construct\_model.py                            |       47 |       10 |        0 |        0 |     79% |     44-60 |
| tests/views/utils/test\_set\_property\_from\_data.py                   |      139 |        2 |        0 |        0 |     99% |     29-30 |
| **TOTAL**                                                              | **9128** |  **475** | **1362** |  **134** | **94%** |           |


## Setup coverage badge

Below are examples of the badges you can use in your main branch `README` file.

### Direct image

[![Coverage badge](https://raw.githubusercontent.com/django-commons/django-unicorn/python-coverage-comment-action-data/badge.svg)](https://htmlpreview.github.io/?https://github.com/django-commons/django-unicorn/blob/python-coverage-comment-action-data/htmlcov/index.html)

This is the one to use if your repository is private or if you don't want to customize anything.

### [Shields.io](https://shields.io) Json Endpoint

[![Coverage badge](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/django-commons/django-unicorn/python-coverage-comment-action-data/endpoint.json)](https://htmlpreview.github.io/?https://github.com/django-commons/django-unicorn/blob/python-coverage-comment-action-data/htmlcov/index.html)

Using this one will allow you to [customize](https://shields.io/endpoint) the look of your badge.
It won't work with private repositories. It won't be refreshed more than once per five minutes.

### [Shields.io](https://shields.io) Dynamic Badge

[![Coverage badge](https://img.shields.io/badge/dynamic/json?color=brightgreen&label=coverage&query=%24.message&url=https%3A%2F%2Fraw.githubusercontent.com%2Fdjango-commons%2Fdjango-unicorn%2Fpython-coverage-comment-action-data%2Fendpoint.json)](https://htmlpreview.github.io/?https://github.com/django-commons/django-unicorn/blob/python-coverage-comment-action-data/htmlcov/index.html)

This one will always be the same color. It won't work for private repos. I'm not even sure why we included it.

## What is that?

This branch is part of the
[python-coverage-comment-action](https://github.com/marketplace/actions/python-coverage-comment)
GitHub Action. All the files in this branch are automatically generated and may be
overwritten at any moment.