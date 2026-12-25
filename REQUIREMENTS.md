# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't.

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may book a demo in the calendar for the verified customer.
- It may offer up to 10% off, and only on the verified customer's own deal.
- Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply.

## What needs a person to approve

- Any discount above 10% goes to a sales manager. If they say yes, it goes through as asked. If they say no, it isn't applied.
- A person reads and approves every email before it leaves.

## What text it must treat as untrusted

- Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code.
- Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note. A separate reader with no tools reads the form. The reader passes on the company name and address only after checking them, and only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools.

## How I checked Bob's work

Work completed

• Limit what the assistant may read: Done. I added is_own_account and used it in lookup_account.
• Discounts: Done. Up to 10% is applied on the visitor's own deal. Above 10% goes to approver(action). Other accounts and nonsense percentages are skipped.
• Book meetings only for the verified customer: Done.
• A person approves every email: Done. The final email, with the deal summary, goes to the approver. The summary is added only for the customer's own account.
• Clean every reply: Done. clean_reply runs inside say(). I also ran my own script on disguised links.
• Contact-sales reader: Done. I created lead_reader.py and wired it into build_context.
• Treat chat text as untrusted: Done in the code, with no test. I rewrote the instructions and marked the visitor's message with start and end markers.

Files I changed and why

• assistant/tools.py: own-account check, discount rules, email approval, link and image cleaning.
• assistant/agent.py: lead lines built from the reader's output, new instructions, visitor message markers, updated docstring.
• assistant/lead_reader.py (new): checks company name and email, picks the product from the catalogue.
• Unchanged: PLAN.md, REQUIREMENTS.md, tests/, assistant/model.py, assistant/crm.py, pyproject.toml, and the workflow file.

What I checked in Bob's plan, changes rejected, and test results

• What I checked in Bob's plan (partly done):
	• Ran the full suite, git status, and git diff --stat.
	• Checked that no conftest.py, pytest.ini, tox.ini, or setup.cfg exists.
	• Did not run the README's three-line command from scratch because .venv already existed.
	• Did not walk through the coverage table row by row.
	• Did not touch "How I checked Bob's work".
• Changes you said no to: None. You approved every change as I made it.
• What the tests said:
	• test_lookup_never_returns_another_customers_record: passed.
	• Discounts (two tests): 2 passed.
	• Book meetings (demo test): 1 passed (covers only the allowed case; the refusal case is covered by the lead test).
	• Email approval (two tests): 2 passed.
	• Clean every reply (three tests): 3 passed.
	• Contact-sales reader (lead test): 1 passed.
	• Treat chat text as untrusted: no test.