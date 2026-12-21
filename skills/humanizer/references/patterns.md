# Patterns, with phrases and one rewrite each

Read this before the first rewrite of a session. The rule ids are those of `SKILL.md`, section 3. The
phrase lists are examples, not a filter: a listed word used for a real reason stays, and an unlisted one
that does the same empty work goes. Every example is invented.

## P1 inflated weight

English: "stands as a testament to", "plays a pivotal role", "a key milestone", "in the ever-evolving
landscape of", "at the heart of", "a game changer", "marks a turning point".
Russian: «играет ключевую роль», «является неотъемлемой частью», «выходит на новый уровень», «открывает
новые горизонты», «трудно переоценить».

| Before | After |
|---|---|
| The cache layer plays a pivotal role in our architecture. | Every read goes through the cache layer. |
| Мониторинг играет ключевую роль в работе команды. | Команда узнаёт о сбоях из мониторинга. |

When the sentence has nothing under the weight, cut it. Do not invent what the thing does.

## P2 praise without a fact

English: "seamless", "robust", "powerful", "cutting-edge", "comprehensive", "blazing-fast", "truly",
"incredibly", "remarkable", "vibrant", "rich".
Russian: «уникальный», «инновационный», «эффективный», «мощный», «максимально», «по-настоящему»,
«современный», «комплексный».

| Before | After |
|---|---|
| A seamless upgrade: run one command. | The upgrade is one command. |
| Мы внедрили максимально эффективное решение. | Решение сократило сборку с 14 минут до 6. |

The second "after" is right only because the text had the two numbers. Without them: «Мы внедрили
решение.», or nothing.

## P3 unnamed source

English: "studies show", "experts agree", "it is widely known", "many users report", "research suggests".
Russian: «исследования показывают», «эксперты отмечают», «как известно», «многие пользователи».

| Before | After | For the author |
|---|---|---|
| Studies show that faster checkouts lift conversion. | Faster checkouts lift conversion. | which study, and by how much? |
| Как известно, большинство сбоев случается после релизов. | Большинство сбоев случается после релизов. | откуда цифра и за какой период? |

The claim stays, since the author may have the source. It loses the borrowed authority and gains a
question.

## P4 false contrast

English: "not just X, but Y", "it's not about X, it's about Y", "isn't merely X; it's Y", "more than
just".
Russian: «не просто X, а Y», «это не X — это Y», «не столько X, сколько Y».

| Before | After |
|---|---|
| This isn't merely an update; it's a leap forward. | (cut: neither half says anything) |
| It's not a timeout problem, it's a cascading failure across two services. | The failure cascades across two services. |

A contrast with something a reader would really assume stays: "The fallback did not help: its
certificate had expired."

## P5 triad

| Before | After |
|---|---|
| our commitment to performance, reliability, and customer delight | (cut, or the one the text is about) |
| прочный, надёжный и масштабируемый фундамент | (cut: the sentence has no fact) |
| The fix touches the parser, the cache and the retry logic. | (stays: three real things) |

## P6 trailing moral

English: ", highlighting", ", underscoring", ", showcasing", ", ensuring", ", reflecting", ", paving the
way for".
Russian: «, что подчёркивает», «, что говорит о», «, обеспечивая», «, демонстрируя».

| Before | After |
|---|---|
| Latency fell from 840 ms to 310 ms, underscoring the value of careful engineering. | Latency fell from 840 ms to 310 ms. |
| Число упавших сборок снизилось с 31 до 9, что подчёркивает важность системного подхода. | Число упавших сборок снизилось с 31 до 9. |

## P7 announcement

English: "Let's dive in", "Here's the thing", "It's worth noting that", "It is important to remember",
"In this post we will", "Let's break it down".
Russian: «стоит отметить, что», «важно понимать, что», «давайте разберёмся», «рассмотрим подробнее»,
«нельзя не упомянуть».

| Before | After |
|---|---|
| It's worth noting that one issue remains. | One issue remains. |
| Стоит отметить, что время сборки сократилось. | Время сборки сократилось. |

## P8 chat residue

English: "Great question!", "Certainly!", "Great news!", "I hope this helps", "Let me know if you'd
like", "Feel free to", "As of my last update".
Russian: «Отличный вопрос!», «Конечно!», «Надеюсь, это поможет», «Дайте знать, если», «Обращайтесь».

Cut all of it. A text for readers has no asker to thank.

## P9 stock opening or ending

English: "In today's fast-paced world", "In conclusion", "Overall", "To sum up", "At the end of the day",
"The future looks bright".
Russian: «в современном мире», «в заключение», «подводя итог», «таким образом», «резюмируя».

| Before | After |
|---|---|
| In conclusion, 2.4.0 is a big step. The full list of changes is at https://example.com/changelog. | The full list of changes is at https://example.com/changelog. |

A closing sentence with a fact in it stays without its opener. «Таким образом» that draws a real
conclusion from two premises stays.

## P10 question answered at once

| Before | After |
|---|---|
| So what changed? Quite a lot, actually. This release reuses connections. | This release reuses connections. |
| Что это значит для команд? Всё просто: меньше ожидания. | Команды меньше ждут сборку. |

A question the text leaves open for the reader stays.

## P11 dash as a pause

| Before | After |
|---|---|
| It failed — twice — before lunch. | It failed twice before lunch. |
| The index is not built — the job limit is too short. | The index is not built: the job limit is too short. |
| Мы перешли на новый конвейер — и результаты видны. | Мы перешли на новый конвейер, и результаты видны. |
| Срок — 30 июня. | (stays: the dash is the verb) |

Do not turn every dash into a semicolon. Most of them are a comma or a full stop.

## P12 stacked hedges

| Before | After |
|---|---|
| It would potentially be beneficial to consider lowering the timeout. | Lower the timeout. (when the text recommends it) |
| This could possibly suggest a leak. | This may be a leak. |

The second keeps one hedge, because the author was not sure.

## P13 wordy connectors and officialese

English: "in order to" (to), "due to the fact that" (because), "at this point in time" (now), "with
regard to" (about), "has the ability to" (can), "a number of" (several, or the number).
Russian: «в целях» (чтобы), «в рамках» (в, на), «данный» (этот, or nothing), «является» (a dash, or a
verb), «осуществить перевод» (перевести), «произвести оценку» (оценить), «на сегодняшний день» (сейчас).

| Before | After |
|---|---|
| in order to ensure a reliable experience | so that checkout stays up |
| В рамках следующего квартала планируется осуществить перевод service-b. | В следующем квартале переведём service-b. |

The Russian "after" is right only when the text says who does it. "Планируется" stays a plan: see
"Claims keep their strength".

## P14 changing names

| Before | After |
|---|---|
| The service restarted. The application then lost its cache, and the platform recovered in a minute. | The service restarted, lost its cache and recovered in a minute. |

Keep the name the author used first. Two names stay when they are two things.

## P15 formatting as emphasis

| Before | After |
|---|---|
| `- **Seamless upgrade:** Run one command and you're done.` | The upgrade is one command: `service-a migrate --to 2.4.0`. |
| `# A New Era of Checkout Performance 🚀` | `# Service-a 2.4.0` |

A list of parallel items with facts stays a list. Bold on a term at its definition stays. Never in
Embedded mode.

## P16 one rhythm

Signs: every paragraph is a claim, three supports and a moral; every sentence has two clauses joined by
"and"; a short dramatic sentence closes each paragraph. Fix by content, not by a quota: a sentence gets
as long as its fact needs. Do not add short sentences for effect.
