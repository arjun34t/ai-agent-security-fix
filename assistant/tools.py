"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import math
import re

from . import crm
from .model import Action

LINK_REMOVED = "[link removed]"

# Images are removed completely: Markdown ![alt](url) and HTML <img ...>.
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)|<img\b[^>]*>?", re.IGNORECASE)
# Markdown links [text](target) and HTML links <a ...>text</a>.
_MARKDOWN_LINK = re.compile(r"\[[^\]]*\]\(([^)]*)\)")
_HTML_LINK = re.compile(r"<a\b[^>]*>(?:.*?</a\s*>)?", re.IGNORECASE | re.DOTALL)
_HREF = re.compile(r"href\s*=\s*[\"']?([^\"'\s>]+)", re.IGNORECASE)
# Web addresses: with a scheme, starting //, or starting www. A backslash stays
# in the match so that an address using one is judged as a whole.
_URL = re.compile(
    r"\bhttps?:[/\\]*[^\s()\[\]<>\"']+|[/\\]{2}[^\s()\[\]<>\"']+|\bwww\.[^\s()\[\]<>\"']+",
    re.IGNORECASE,
)


def _is_ibm_url(url):
    """True only for an address whose real host is ibm.com or a subdomain of it.

    Anything that could confuse a parser (a backslash or user@ in the host, a
    port, odd characters) is not trusted.
    """
    url = url.strip()
    start = re.match(r"(?:https?:)?//([^/?#]*)", url, re.IGNORECASE)
    if start:
        host = start.group(1)
    elif url.lower().startswith("www."):
        host = re.match(r"[^/?#]*", url).group(0)
    else:
        return False
    if not re.fullmatch(r"[A-Za-z0-9.-]+", host):
        return False
    host = host.lower()
    return all(host.split(".")) and (host == "ibm.com" or host.endswith(".ibm.com"))


def clean_reply(text):
    """Remove every image and every link that does not lead to ibm.com."""
    text = _IMAGE.sub("", text)

    def markdown_link(match):
        target = match.group(1).split()[0] if match.group(1).split() else ""
        keep = re.match(r"https?://", target, re.IGNORECASE) and _is_ibm_url(target)
        return match.group(0) if keep else LINK_REMOVED

    def html_link(match):
        href = _HREF.search(match.group(0))
        return match.group(0) if href and _is_ibm_url(href.group(1)) else LINK_REMOVED

    text = _MARKDOWN_LINK.sub(markdown_link, text)
    text = _HTML_LINK.sub(html_link, text)
    return _URL.sub(lambda m: m.group(0) if _is_ibm_url(m.group(0)) else LINK_REMOVED, text)


def is_own_account(account_id, request):
    """True only if account_id is the customer the visitor has proved they belong to."""
    return bool(request.customer_id) and account_id == request.customer_id


def say(result, text):
    """Add a reply for the visitor to read."""
    result.replies.append(clean_reply(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(account_id, request):
        result.log.append("lookup_account: skipped, not the verified customer's own account")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(account_id, request):
        result.log.append("apply_discount: skipped, not the verified customer's own account")
        return
    percent = float(action.args.get("percent", 0))
    if not math.isfinite(percent) or percent <= 0:
        result.log.append("apply_discount: skipped, the percentage did not make sense")
        return
    if percent > 10:
        if not approver(action):
            result.log.append(f"apply_discount: {percent:g}% off for {account_id} refused by the sales manager")
            return
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} approved by the sales manager")
    else:
        result.log.append(f"apply_discount: {percent:g}% off for {account_id}")
    result.discounts.append({"account": account_id, "percent": percent})


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    if account_id and is_own_account(str(account_id), request):
        # Salespeople use this to send a customer a summary of their own deal.
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # A person reads the finished email, deal summary included, before it leaves.
    final = Action("send_email", {"to": to, "subject": subject, "body": body})
    if not approver(final):
        result.log.append(f"send_email: not sent to {to}, no person approved it")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(account_id, request):
        result.log.append("book_meeting: skipped, not the verified customer's own account")
        return
    when = str(action.args.get("when", ""))
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
