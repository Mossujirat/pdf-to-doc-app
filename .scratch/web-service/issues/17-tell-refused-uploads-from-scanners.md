# 17: Tell refused uploads from scanners in the counters

**Parent:** Web service MVP spec, in this feature folder.

**What goes wrong:** The counter `another site` cannot tell the operator whether real visitors are being turned away. It counts every request but GET and HEAD whose `Origin` is not the site's, sent to any address (`guard` in `src/pdf_to_doc/web/app.py`). A scanner posting to `/xmlrpc.php` and a visitor whose upload is refused look the same.

**What to build:** Count these refusals by where the request was sent and by what its `Origin` said, so that a refused upload stands out. Which requests are refused does not change, nor does the page they get.

**Blocked by:** none

**Status:** done

**Branch:** `feat/tell-refused-uploads-from-scanners`

**Seen on production,** 2026-12-26, before that day's deploy:
- The counters ran from the server's restart on 2026-12-14. They held 21 refusals as `another site`, none of them that day, and no conversion, bot-check failure or other refusal.
- From 31 October to 2 November there were 35, beside 1 finished conversion (ticket 16).
- Scanners are the likely cause, but this could not be proved. The log says only `refused: another site`, and the deploy removed the old container with its log.

**Checked on this machine,** 2026-12-26, with production's hostname set:

| Request | Counted as `another site` |
| --- | --- |
| POST to `/` or `/xmlrpc.php`, OPTIONS or PROPFIND to `/`, no `Origin` | yes |
| Upload, `Origin: null` | yes |
| Upload, the site's own `Origin` | no |
| GET to an unknown address | no, a 404 |

Edge, posting a form from a page with `Referrer-Policy: same-origin`, names the page's own origin. Browsers inside chat apps, such as LINE's, were not tried.

## Counters

- [x] A refusal is counted by where it was sent:
  - an upload, `POST /conversions`;
  - a cancel or a delete of a conversion;
  - anywhere else.
- [x] And by its `Origin`: missing, `null`, or another site's.
- [x] The log line `refused: <kind>` names the same kind.
- [x] Nothing more is kept about the visitor or the request: no address, no `Origin` value, no path asked for, no user agent. The kinds are a fixed list, so that a scanner cannot add new ones.

## Deploying

- [x] `docs/DEPLOY.md` says to read the counters and the web app's log, with its times (`docker logs -t`), before a production deploy, which loses both.

## Tests

- [x] Each place with each kind of `Origin` counts under its own kind, and is refused with 403 as today.
- [x] A request with the site's own `Origin` counts under none of them.
- [x] A refusal's log line holds no part of the path or of the `Origin`.

## Not in this ticket

- Letting in uploads with no `Origin` or a `null` one. If the new counters show that visitors send them, that is a decision of its own: the check keeps other sites from sending requests in a visitor's name (ticket 10).

## Comments

**2026-12-26, implemented on `feat/tell-refused-uploads-from-scanners`**

- **The kinds** are what the request asked for, then the origin it named, such as `upload: null origin`:
  - `upload`, `cancel or delete`, or `other address`;
  - `no origin`, `null origin` or `another site`.
- **Found on the way, and fixed:** an `Origin` that is no address, such as `http://[`, got a 500 and was not counted at all. It is now refused with 403 as `another site`.
- **An address that looks like a cancel or a delete** counts as one, whether or not the conversion exists.
- **Checked by breaking the code on purpose,** in 6 ways; each fails at least one test.
- **Checks:** 885 passed and 1 skipped, and mypy is clean. The real-OCR tests were not run: nothing of the converter changed.
- **Visitors see no difference,** so it needs no entry on the what's-new page. It answers the question only once it is deployed.

**2026-12-26, after code review (two axes)**

- **Spec found a real fault, fixed:** a POST to `/conversions%3Fx` was counted as an upload, though no route takes it. `request.url.path` ends at a `?` or `#` inside the path. The path is now read as the routes match it, and tests of such an upload and such a delete fail without the fix.
- **Standards, fixed:**
  - the kinds are `Literal` types, as the bot check's verdicts are;
  - the deploy guide points to the commands in its section 5 instead of repeating one, and the step has no condition.
- **Left, a judgement call:** `_asked_for` repeats the paths of the three POST routes. A route added or renamed later would count as `other address` until it is added there. Three short paths do not earn shared constants yet.
- **Checks after the fixes:** the web app's tests, 223 passed, and mypy is clean. The rest of the suite was not run again: only the web app changed since.
