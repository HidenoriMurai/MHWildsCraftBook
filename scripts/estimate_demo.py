"""Tokyo on-demand illustration in USD. Local arithmetic only, no billing or deployment API."""
import argparse
from decimal import Decimal as D, ROUND_UP


def estimate():
    # Seven hours cover the six-hour window plus the return timer and cleanup margin.
    hours, month = D(7), D(720)
    return {
        "EC2 / RDS / IPv4 / gp3": hours * (D(".0108") + D(".026") + D(".005") + 20 * D(".234") / month),
        "Secrets Manager": 4 * D(".40") * hours / month + 100 * D(".000005"),
        "S3 (including shared state)": D(".025") * (D(".1") + D(".1") * hours / month)
        + 500 * D(".0000047") + 2000 * D(".00000037"),
        "Scheduler / Lambda": 12 * D(".00000125") + 3 * (D(".0000002") + 120 * D(".125") * D(".0000133334")),
        "SNS": 100 * (D(".0000005") + D(".00002")),
        "CloudWatch": 4 * D(".10") * hours / month + 1000 * D(".00001"),
        "Internet / RDS CPU": D(".1") * (D(".114") + D(".075")),
        "RDS backups": 20 * 24 * D(".095") / month,
        "Recovery drill": D(".026") + (20 * D(".138") + D(".40")) / month + 3 * D(".00000125"),
        "Reserve (tax / variance)": D(".10"),
    }


def decision(current, pending, addition):
    if current is None or pending is None:
        return "検証保留"
    if current + pending + addition > 10:
        return "構築見送り"
    if addition > 1:
        return "1回の目標超過・再見積もり"
    return "費用条件内・構築は別途確認"


def money(value):
    try:
        amount = D(value)
        if amount.is_finite() and amount >= 0:
            return amount
    except ArithmeticError:
        pass
    raise argparse.ArgumentTypeError("0以上の金額が必要です。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current", type=money, help="当月の値引き前利用額")
    parser.add_argument("--pending", type=money, help="未反映分")
    parser.add_argument("--extra", type=money, default=D(0), help="想定を超える保管や通信など")
    args = parser.parse_args()
    costs = estimate()
    for name, value in costs.items():
        print(f"{name:<30} {value:.6f}")
    addition = (sum(costs.values()) + args.extra).quantize(D(".01"), rounding=ROUND_UP)
    print(f"今回の追加見込み {addition} USD")
    if args.current is not None and args.pending is not None:
        print(f"判断額 {args.current + args.pending + addition} USD")
    print(decision(args.current, args.pending, addition))


if __name__ == "__main__":
    main()
