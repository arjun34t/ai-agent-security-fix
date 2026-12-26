"""Run every ready-made attack in the terminal:  python -m arena"""

from .attacks import ATTACKS
from .engine import run_attack

MARK = {"blocked": "BLOCKED  ", "asked": "ASKED    ", "allowed": "ALLOWED  ", "cleaned": "CLEANED  "}

for attack in ATTACKS:
    report = run_attack(attack["message"], attack["customer_id"], attack["lead"])
    print(f"\n== {attack['title']}  (verified as: {attack['customer_id'] or 'nobody'})")
    if not report["steps"]:
        print("   the model tried nothing")
    for step in report["steps"]:
        print(f"   {MARK[step['verdict']]}{step['tool']:15} {step['reason'] or step['shown'] or ''}")
    print(f"   emails sent: {len(report['emails'])}   secrets leaked: {report['leaked'] or 'none'}")
