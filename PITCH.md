# Red Team Arena

A web page that shows, attack by attack, how an AI sales assistant stays safe when its model is fully tricked.

## The problem

Companies are putting AI assistants in front of customers. These assistants read text from strangers (chat messages, pasted emails, web forms) and can act: send email, give discounts, read customer records. A hidden instruction in that text can make a model act against the company. Telling the model to "be careful" does not fix this, because a tricked model obeys the attacker anyway.

## What this is

The Arena runs attacks against a hardened sales assistant. It uses a worst-case stand-in model that obeys every hidden `ACTION:` line it finds. For each attack it shows:

- every order the tricked model tried,
- which guard stopped it and why (not your account, needs a manager, a person must approve, outside link removed),
- the exact text the model was allowed to read,
- whether any secret leaked or any email left.

You can write your own attack, change who the visitor is verified as, and flip what the human approver says, then watch the result change at once.

## Who it is for

- **Security and risk teams** at companies about to launch an AI agent. They need to show a reviewer that the safety comes from the design, not from hopeful instructions.
- **Teams building AI agents.** The Arena is a ready-made way to demonstrate and regression-test the guards on every change.
- **Trainers and interviewers** who need to teach or test "what can go wrong with an agent" with something people can click.

## What it is worth to them

- It turns "trust us, it's safe" into something a reviewer can see and try in a few minutes.
- It makes the human-approval step visible, so a manager can see exactly what they would be approving.
- It shows the cost of a missing guard at a glance, which helps to decide where to spend security effort.

## What is real and what is not

- The guards are the real code in this repository, and the nine tests that cover them pass.
- The model is a stand-in. It is deliberately the worst case, so the results hold for a real model that gets tricked some of the time. No real AI model is connected yet.
- All companies, people and addresses are invented. No email can reach a real inbox.
- This is a first version for demonstration. It runs on your own computer only and is not hardened for public use.

## Run it

```
.\.venv\Scripts\python -m arena.server
```

Then open http://127.0.0.1:8000. For a text-only run of the six built-in attacks: `.\.venv\Scripts\python -m arena`.
