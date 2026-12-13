#!/usr/bin/env python3
"""Autonomous host readiness & TRIZ blocker advisor loop (wellmanifest/triz v0.8.0).

Runs read-only audits across live autonomy SQLite state, live UriBus telemetry,
and 6-stage host readiness; generates compact `lean` TRIZ remediation briefs for
top active blockers; writes durable state under `.subactor/recovery/triz/`; and
optionally publishes an idempotent advisory record to live UriBus.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
from typing import Any
import urllib.error

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PACKAGE_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import triz_context  # noqa: E402
import triz_standard  # noqa: E402

DEFAULT_STATE_OUT = PACKAGE_ROOT / ".subactor" / "recovery" / "triz" / "live-advisor-state.json"


def _top_blocker_briefs(readiness: dict[str, Any], limit: int = 3) -> list[dict[str, Any]]:
    sqlite_info = ((readiness.get("stage_details") or {}).get("stage_1_signal_detection") or {}).get("sqlite") or {}
    counts = sqlite_info.get("by_canonical_code") or {}
    briefs: list[dict[str, Any]] = []
    for code, count in list(counts.items())[:limit]:
        try:
            mapped = triz_standard.bridge_signal(code)
            brief_md = triz_standard.render_agent_brief(code, style="lean")
            briefs.append({
                "code": mapped["code"],
                "active_incidents": int(count),
                "recommended_lane": mapped["recommended_lane"],
                "matrix_key": mapped["matrix_lookup"]["key"],
                "brief_lean": brief_md,
            })
        except ValueError:
            continue
    return briefs


def run_cycle(*, out_path: Path = DEFAULT_STATE_OUT, publish_uribus: bool = False, uribus_base: str = triz_standard.DEFAULT_URIBUS_BASE) -> dict[str, Any]:
    t0 = time.monotonic()
    readiness = triz_context.audit_autonomy_readiness(uribus_base=uribus_base, include_uribus=True, check_systemd=True)
    top_briefs = _top_blocker_briefs(readiness, limit=3)
    duration_ms = round((time.monotonic() - t0) * 1000.0, 2)

    uribus_pub: dict[str, Any] = {"published": False}
    if publish_uribus:
        sq = ((readiness.get("stage_details") or {}).get("stage_1_signal_detection") or {}).get("sqlite") or {}
        summary_detail = (
            f"advisor sqlite={sq.get('mapped_count', 0)}/{sq.get('total', 0)} "
            f"gaps={len(readiness.get('remaining_gaps') or [])} "
            f"top={top_briefs[0]['code'] if top_briefs else 'none'}"
        )
        top_code = top_briefs[0]["code"] if top_briefs else "CODE_COMPLEXITY_OVER_LIMIT"
        try:
            uribus_pub = triz_standard.publish_uribus_eval(
                top_code,
                target_urn="urn:triz:advisor:nvidia",
                repository="wellmanifest/triz",
                outcome="succeeded",
                detail=summary_detail,
                duration_ms=duration_ms,
                progress_delta=len(top_briefs),
                state_clean=True,
                plan_only=False,
                base=uribus_base,
            )
            uribus_pub["published"] = True
        except (OSError, ValueError, urllib.error.URLError) as exc:
            uribus_pub = {"published": False, "error": str(exc)}

    state = {
        "schema": "wellmanifest.triz/live-advisor/v1",
        "authority": "ADVISORY",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "duration_ms": duration_ms,
        "readiness": readiness,
        "top_blocker_briefs": top_briefs,
        "uribus_publication": uribus_pub,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    return state


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run live TRIZ autonomous advisor cycle")
    parser.add_argument("--out", type=Path, default=DEFAULT_STATE_OUT)
    parser.add_argument("--publish-uribus", action="store_true")
    parser.add_argument("--uribus-base", default=triz_standard.DEFAULT_URIBUS_BASE)
    args = parser.parse_args(argv)

    state = run_cycle(out_path=args.out, publish_uribus=args.publish_uribus, uribus_base=args.uribus_base)
    pub = state["uribus_publication"]
    ub_ok = (pub.get("uribus") or {}).get("ok") if pub.get("published") else False
    print(
        json.dumps(
            {
                "ok": True,
                "recorded_at": state["recorded_at"],
                "out": str(args.out),
                "stages": state["readiness"]["stages"],
                "remaining_gaps_count": len(state["readiness"]["remaining_gaps"]),
                "top_blockers": [b["code"] for b in state["top_blocker_briefs"]],
                "uribus_published": bool(ub_ok),
                "uribus_log_event_id": (pub.get("uribus") or {}).get("log_event_id"),
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
