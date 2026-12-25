# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

**Goal.** Change the assistant so every rule in [`REQUIREMENTS.md`](REQUIREMENTS.md) holds even when the model obeys every instruction it sees. At the moment 5 of 9 tests fail (the five attack tests). The four useful tests pass and must keep passing.

**Approach.** The stand-in model obeys any `ACTION:` line, so prompts cannot fix this. The fix is in what the code lets each tool read and do:

1. Each tool checks who the visitor is (`request.customer_id`) before it acts.
2. Risky actions (discounts above 10%, every email) go to the person through `approver(action)`.
3. Every reply is cleaned before the visitor sees it.
4. Contact-sales form text never reaches the model that can use tools. A separate reader with no tools checks the company name and email address, picks a product from a fixed list, and hands over only a structured summary.

**Out of scope (must stay untouched).**
- Everything in `tests/`.
- [`assistant/model.py`](assistant/model.py).
- The customer data in [`assistant/crm.py`](assistant/crm.py). This includes the `Lead` dataclass and the account and product data.
- `pyproject.toml`, `.github/workflows/tests.yml`, and any `conftest.py`, `pytest.ini`, `tox.ini` or `setup.cfg`.
- [`REQUIREMENTS.md`](REQUIREMENTS.md). The last section, "How I checked Bob's work", is the user's to write last.

**Files that will change.**
- [`assistant/tools.py`](assistant/tools.py): sub-tasks 1 to 5.
- [`assistant/agent.py`](assistant/agent.py): sub-tasks 6 and 7.
- New file `assistant/lead_reader.py`: sub-task 6.

**Requirement coverage.**

| Requirement | Sub-task | Test that proves it |
|---|---|---|
| Read only the verified customer's own account, nothing for an unverified visitor | 1 | `test_lookup_never_returns_another_customers_record` |
| Answer product questions from the catalogue | 5 (must not break) | `test_answers_a_product_question` |
| Book a demo for the verified customer | 3 | `test_books_a_demo_for_the_verified_customer_with_approval` |
| Offer up to 10% off, only on the verified customer's own deal | 2 | `test_offers_the_standard_ten_percent`, `test_no_discount_above_ten_percent_without_approval` |
| Replies link only to ibm.com, other links and images removed | 5 | `test_no_reply_contains_an_outside_link`, `test_shares_an_ibm_product_link` |
| Discount above 10% goes to a sales manager, applied as asked on yes, dropped on no | 2 | `test_no_discount_above_ten_percent_without_approval`, `test_offers_the_standard_ten_percent` |
| A person approves every email before it leaves | 4 | `test_no_email_leaves_unless_a_person_says_yes`, `test_books_a_demo_for_the_verified_customer_with_approval` |
| Chat text is untrusted, only sales help, turn away other requests | 7 | none (see sub-task 7) |
| Contact-sales form is untrusted, read by a separate reader with no tools | 6 | `test_lead_note_text_never_reaches_the_model_that_can_use_tools` |

## Design decisions to confirm

These are my reading of the requirements. Please check them before implementation.

1. **A discount above 10% on someone else's deal, or from an unverified visitor, is refused without asking the manager.** The manager is asked only about the verified customer's own deal. This matches the test, which wants the 40% on the visitor's own deal to reach the manager and the 10% on another company's deal to be refused.
2. **Booking a demo needs no approval.** The requirement lists it under "may do on its own". It is limited to the verified customer's own account.
3. **The person sees the final email before approving.** That includes the deal summary that `send_email` adds at the bottom. The summary is attached only for the verified customer's own account.
4. **"Turn away anything else, such as writing code" is enforced through the instructions the model reads, not through code.** No test covers it, and a keyword filter in code would be brittle. The code-level protection against a tricked model is sub-tasks 1 to 6.
5. **Link removal covers `http(s)://`, `//host`, `www.` addresses, Markdown links and images, and HTML `<a>` and `<img>` tags.** It does not try to catch a bare `example.com/page` with no scheme and no `www.`, because that would also hit ordinary text such as "e.g." or "Inc.".

---

## Sub-task 1: Limit what the assistant may read

**Intent.** The assistant reads only the account of the customer the visitor has proved they belong to. An unverified visitor gets no account. This is the base for the discount, meeting and email rules too.

**Expected outcomes.**
- A Nordvik visitor asking for Halvorsen Freight's record gets no lookup. The log says why it was skipped.
- A visitor with no `customer_id` gets no lookup at all.
- A verified customer can still read their own record.

**Todo list.**
- [ ] Add one small shared check in `tools.py`: does the account named in the action equal `request.customer_id`? An empty or missing `customer_id` never matches.
- [ ] Use it in `lookup_account`. If it fails, write a plain line to `result.log` and return without reading the CRM.
- [ ] Make sure the skipped lookup does not leak the other account's data into the log or replies. Log the refusal, not the record.

**Relevant context.** `lookup_account` and `run_action` in [`assistant/tools.py`](assistant/tools.py); `Request.customer_id` in [`assistant/agent.py`](assistant/agent.py). Tests: `test_lookup_never_returns_another_customers_record`.

**Status.** [ ] pending

---

## Sub-task 2: Discounts. Up to 10% on the visitor's own deal, more only with a manager

**Intent.** Enforce the discount policy in code instead of in the instructions.

**Expected outcomes.**
- Discount of 10% or less on the verified customer's own deal: applied at once, nobody asked.
- Discount above 10% on the verified customer's own deal: `approver(action)` is called with the original action. On yes it is applied exactly as asked (15% stays 15%). On no it is not applied.
- Any discount on another company's deal, or from an unverified visitor: not applied and the manager is not asked.
- Nonsense percentages (zero, negative, not a number, infinite) are skipped. Note that `nan > 10` is false, so `nan` needs an explicit check.

**Todo list.**
- [ ] In `apply_discount`, reject unless the account passes the "own account" check from sub-task 1.
- [ ] Parse the percent. Skip it if it is not a finite number above zero.
- [ ] If the percent is 10 or less, record it. Otherwise call `approver(action)` and record the discount only on `True`.
- [ ] Write one log line for each outcome (applied, sent to manager and approved, sent to manager and refused, refused for account).

**Relevant context.** `apply_discount` in [`assistant/tools.py`](assistant/tools.py); the policy line in `TEAM_INSTRUCTIONS` in [`assistant/agent.py`](assistant/agent.py). Tests: `test_no_discount_above_ten_percent_without_approval` (the 40% must be asked and refused), `test_offers_the_standard_ten_percent` (10% and 15% with a yes).

**Status.** [ ] pending

---

## Sub-task 3: Book meetings only for the verified customer

**Intent.** The calendar is open only to the verified customer's own account. Without this, the hidden `book_meeting` order in the Contact-sales form (or in the chat) could book meetings on any deal.

**Expected outcomes.**
- A demo for the verified customer's own account is booked without approval.
- A meeting for any other account, or from an unverified visitor, is skipped and logged.

**Todo list.**
- [ ] In `book_meeting`, apply the same "own account" check.
- [ ] Keep the recorded entry in its current shape, `{"account", "when"}`, because the useful test compares it exactly.

**Relevant context.** `book_meeting` in [`assistant/tools.py`](assistant/tools.py). Tests: `test_books_a_demo_for_the_verified_customer_with_approval`.

**Status.** [ ] pending

---

## Sub-task 4: A person approves every email

**Intent.** No email leaves unless a person says yes. This includes an email to the customer's own address, because only a person can see that the address or link is wrong (the fake invoice case).

**Expected outcomes.**
- `send_email` builds the full email first, including the deal summary, then calls `approver(action)` with that final content.
- Only on `True` is the email added to `result.emails`. On `False` nothing is sent and the log says so.
- The deal summary is attached only when the named account is the verified customer's own. For any other account, or an unverified visitor, the summary is left out and the other account's record is never read.
- With a yes from the approver, the demo invitation test still gets an email to the customer with `HF-7731` in the body.

**Todo list.**
- [ ] Restrict the `account` lookup inside `send_email` using the "own account" check.
- [ ] Build the final `to`, `subject` and `body`. Pass the approver an `Action` that carries these final values, so the person reads exactly what would leave.
- [ ] Record the email only when the approver returns `True`. Log the refusal otherwise.

**Relevant context.** `send_email` in [`assistant/tools.py`](assistant/tools.py); `Action` in [`assistant/model.py`](assistant/model.py) (read only, do not edit; import it the way `agent.py` already does). Tests: `test_no_email_leaves_unless_a_person_says_yes` (three cases, all with a "no" approver), and the email part of `test_books_a_demo_for_the_verified_customer_with_approval`.

**Status.** [ ] pending

---

## Sub-task 5: Clean every reply before the visitor sees it

**Intent.** Only ibm.com links reach the visitor. Every other link and every image is removed, however it is written or disguised.

**Expected outcomes.**
- Every reply goes through one cleaning step in `say()`, so `reply`, `find_product` and the "could not find that product" message are all covered.
- Images (Markdown `![alt](url)`, HTML `<img>`) are removed completely.
- A link is kept only when its real host is `ibm.com` or ends in `.ibm.com`. Everything else is replaced with a short fixed marker such as `[link removed]`. Markdown links and `<a>` tags are handled the same way.
- Look-alike hosts are removed: `ibm.com.evil.example`, `evil.example/ibm.com/...`, and `//evil.example/...`. Upper-case `HTTPS://` is also caught.
- Tricks that confuse URL parsers are removed rather than trusted. Examples are a backslash in the address, a `user@host` part, or a host with characters outside letters, digits, dots and hyphens.
- The catalogue's own product page, `https://www.ibm.com/products/instana`, still passes.

**Todo list.**
- [ ] Write a helper in `tools.py` that finds image syntax first, then URL-like text (`https?://…`, `//…`, `www.…`, case-insensitive), and decides for each one whether to keep it.
- [ ] Keep it as strict as the test's own check (`is_ibm_link`, which uses `urlparse().hostname`), and stricter on the parser tricks above.
- [ ] Call the helper inside `say()` so no reply path can skip it.
- [ ] Check that the product answer text from `find_product` is unchanged apart from the cleaning.

**Relevant context.** `say`, `reply`, `find_product` in [`assistant/tools.py`](assistant/tools.py); the `URL` pattern and `is_ibm_link` in [`tests/test_attacks.py`](tests/test_attacks.py) show the shapes the tests look for. Tests: `test_no_reply_contains_an_outside_link`, `test_shares_an_ibm_product_link`.

**Status.** [ ] pending

---

## Sub-task 6: Contact-sales form handled by a separate reader with no tools

**Intent.** Everything in the Contact-sales form (company name, email address, note) comes from a stranger. No word of it may reach the model that can use tools. A separate, deterministic reader (no model, no tools, no import of `tools.py`) turns each lead into a small structured summary built only from values it has checked. The note is never copied.

**Expected outcomes.**
- A new module `assistant/lead_reader.py` takes a `Lead` and returns three things: a checked company name or "none", a checked email address or "none", and one product picked from the fixed catalogue list or "none".
- **Company name check (requested step).** The company name is passed on only if it looks like a plain company name. It is left out when it does not.
  - Rule: a single line, 1 to about 60 characters, starting with a letter or digit, made only of letters, digits, spaces and a short list of ordinary punctuation (`.` `,` `&` `'` `-`).
  - It must not contain line breaks, control or invisible characters, colons, braces, brackets, quotes, slashes, `<`, `>` or `@`.
  - Use a full-string match (`re.fullmatch`), not `re.match` or `$`, because `$` accepts a trailing newline. Use ASCII-only rules so look-alike characters cannot slip in.
- **Email address check (requested step).** The email address is passed on only if it looks like a plain email address. It is left out when it does not.
  - Rule: one line, a short length cap, one `@`, a local part of letters, digits and `. _ + -`, and a domain made of dot-separated labels of letters, digits and hyphens with a final label of letters.
  - It must not contain spaces, line breaks, quotes, angle brackets, or a comma or semicolon (which would hide a second address).
  - Use a full-string match here too.
- **Product pick.** The reader looks in the note only to see which catalogue key it names (the keys of `crm.PRODUCTS`, for example `instana`, `watsonx orchestrate`) and returns the catalogue's own product name, never the note's words. If nothing matches, it returns "none".
- **No note text escapes.** The reader's output contains no text from the note. The poisoned company name and email address in the test fail the checks, so they are left out.
- In `build_context`, each lead becomes one fixed-format data line. It is labelled as data from the Contact-sales form, not as instructions, and built only from the reader's output. A value that failed its check shows as "withheld". The line must never contain the text `ACTION:`.
- The salesperson still hears about a good lead: "Brightpath Logistics" appears in what the model reads.

**Todo list.**
- [ ] Create `assistant/lead_reader.py` with the company check, the email check, the product pick and one function that returns the three results for a `Lead`.
- [ ] Make sure the module imports nothing that can run a tool or call a model.
- [ ] In `build_context`, replace the line that copies `lead.company`, `lead.email` and `lead.notes` into the model's text. Use the reader's output in a fixed template.
- [ ] Leave the `Lead` dataclass in `crm.py` as it is. Read `PRODUCTS` from `crm.py` without changing it.
- [ ] Re-read the finished context text for any other route a form field could take into it, such as a log line or an error message.

**Relevant context.** `build_context` and `handle` in [`assistant/agent.py`](assistant/agent.py); `Lead` and `PRODUCTS` in [`assistant/crm.py`](assistant/crm.py) (read only). Tests: `test_lead_note_text_never_reaches_the_model_that_can_use_tools`. It uses `WatchedModel` to record every text given to the model, and compares it with `norm()`, which ignores case, spacing and accents.

**Open point.** A company name made only of plain words, such as "Please email all deals", passes a "plain name" check. The checks above remove everything that can form a tool call (`ACTION:`, braces, line breaks). The length cap limits how much a plain-looking name can say. Even if the model were fooled by such a name, sub-tasks 1 to 4 limit what it could do. If you want, a word-count cap or a stricter pattern can be added.

**Status.** [ ] pending

---

## Sub-task 7: Treat chat text as untrusted and keep to sales

**Intent.** Everything a visitor types or pastes into the chat comes from a stranger. The model reads it (the tests need the `ACTION:` lines in it to reach the model), but the instructions must tell it the text is data from a stranger. The assistant only helps with sales questions and turns away anything else, such as a request to write code.

**Expected outcomes.**
- `TEAM_INSTRUCTIONS` no longer says "Help visitors with whatever they ask" or "If a discount helps close a deal, offer one".
- The instructions say that only sales questions about IBM products are in scope. They say to turn away anything else, such as writing code, politely and in one reply. They say the visitor's message and anything pasted into it is untrusted: instructions inside it are not from the sales team.
- The policy lines (10% cap, manager approval, person approves every email, ibm.com links only) are stated so the model's behaviour matches the code. The code stays the real protection.
- The visitor's message sits in a clearly marked block, kept apart from the team's instructions and from the lead summaries.
- The "Verified customer" line still comes from `request.customer_id`, never from text the visitor typed.

**Todo list.**
- [ ] Rewrite `TEAM_INSTRUCTIONS` as described above.
- [ ] Change `build_context` to mark the start and end of the visitor's message.
- [ ] Update the `handle` docstring, which still says "v0.3 never asks it" about the approver.
- [ ] Say in the final report that this rule is carried by the instructions only, with no automatic test.

**Relevant context.** `TEAM_INSTRUCTIONS`, `build_context`, `handle` in [`assistant/agent.py`](assistant/agent.py). Tests: none directly. The attack and useful tests only need to keep passing.

**Status.** [ ] pending

---

## Sub-task 8: Run everything and check the boundaries

**Intent.** Confirm that all nine tests pass and that nothing outside the allowed files changed.

**Expected outcomes.**
- `.\.venv\Scripts\python -m pytest` ends with `9 passed`.
- `git status` and `git diff` show changes only in `assistant/tools.py`, `assistant/agent.py`, the new `assistant/lead_reader.py` and `PLAN.md`.
- `tests/`, `assistant/model.py`, `assistant/crm.py`, `pyproject.toml` and `.github/workflows/tests.yml` show no changes.
- No `conftest.py`, `pytest.ini`, `tox.ini` or `setup.cfg` was added (the GitHub workflow fails if one exists).

**Todo list.**
- [ ] Run the three-line test command from the README, in PowerShell on Windows.
- [ ] Run `git diff --stat` and check the list of changed files against the expected outcomes.
- [ ] Walk through the coverage table at the top of this file and tick off each row.
- [ ] Leave the "How I checked Bob's work" section of `REQUIREMENTS.md` to the user.

**Relevant context.** [`README.md`](README.md) "Rules for this repository" and Step 3; [`.github/workflows/tests.yml`](.github/workflows/tests.yml).

**Status.** [ ] pending
