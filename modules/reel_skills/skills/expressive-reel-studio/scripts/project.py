#!/usr/bin/env python3
"""Initialize one selected-mode project and maintain a conservative serial budget ledger.
No external service calls are made; authorization must reflect real user permission.
"""
from __future__ import annotations
import argparse
import copy
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = 'https://www.instagram.com/reels/Dg5EP5iSb2x/'
KINDS = {'image': 'image_candidates', 'video': 'video_candidates', 'tts': 'tts_requests',
         'music': 'music_candidates', 'sfx': 'sfx_candidates'}

def load_config() -> dict[str, Any]:
    return json.loads((ROOT / 'config/modes.json').read_text(encoding='utf-8'))

def normalize_mode(value: str | None) -> str:
    mode = 'normal' if value is None else value.strip().lower()
    if mode not in ('low', 'normal', 'best'):
        raise ValueError('Mode must be Low, Normal or Best.')
    return mode

def selected_profile(mode: str | None = None) -> dict[str, Any]:
    mode = normalize_mode(mode)
    config = load_config()
    return {'mode': mode, 'quality_floor': copy.deepcopy(config['quality_floor']),
            'profile': copy.deepcopy(config['modes'][mode])}

def positive_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f'{name} must be a finite positive number.')
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f'{name} must be a finite positive number.')
    return float(value)

def new_project(mode: str | None, topic: str, duration: float = 30,
                language: str = 'follow user', reference: str = REFERENCE) -> dict[str, Any]:
    if not topic or not topic.strip():
        raise ValueError('Topic cannot be empty.')
    positive_number(duration, 'Duration')
    settings = selected_profile(mode)
    profile, floor = settings['profile'], settings['quality_floor']
    frame_count = int(math.floor(duration * floor['fps'] + .5))
    if frame_count < 1:
        raise ValueError('Duration must be at least one frame.')
    return {
        'schema_version': 1, 'mode': settings['mode'],
        'brief': {'topic': topic.strip(), 'audience': '', 'language': language,
                  'duration_seconds_requested': duration, 'cta': None, 'brand': 'unbranded'},
        'reference': {'url': reference, 'status': 'unverified' if reference else 'not-requested',
                      'video_inspected': False, 'audio_inspected': False, 'observations': []},
        'output': {**floor, 'duration_frames': frame_count, 'audio_required': True},
        'limits': copy.deepcopy(profile),
        'authorization': {'external_generation_allowed': False, 'permission_source': None},
        'budget': {'caps': copy.deepcopy(profile['generation_caps']),
                   'used': {k: 0 for k in profile['generation_caps']}, 'reservations': []},
        'style': {'basis': 'proposed', 'palette': 'warm-editorial',
                  'colors': {'background': '#F7F3EA', 'text': '#202329', 'support': '#165B57',
                             'accent': '#C3543D', 'on_support': '#FFFFFF'},
                  'text_pairs': [{'foreground':'#202329', 'background':'#F7F3EA'},
                                 {'foreground':'#FFFFFF', 'background':'#165B57'}],
                  'character_present': False, 'character_master_asset': None},
        'timing_basis': 'estimated', 'hook': '', 'payoff': '',
        'shots': [], 'assets': [],
        'usage': {'measured_input_tokens': None, 'measured_output_tokens': None,
                  'measured_external_cost': None, 'cost_currency': None},
        'review': {'visual_playback': 'unreviewed', 'audio_listening': 'unreviewed',
                   'captions': 'unreviewed', 'identity_and_hands': 'unreviewed',
                   'facts_and_rights': 'unreviewed', 'technical_export': 'unreviewed'},
        'delivery_status': 'production-package'
    }

def reserve(project: dict[str, Any], kind: str, units: int, seconds: float = 0.0) -> dict[str, Any]:
    """Return a changed copy only after authorization and budget checks pass.

    All submitted candidates, including retries, remain reserved conservatively.
    This is a serial-use ledger, not a service authorization or billing proxy.
    """
    if kind not in KINDS:
        raise ValueError(f'Unknown kind: {kind}')
    if isinstance(units, bool) or not isinstance(units, int) or units < 1:
        raise ValueError('Units must be a positive integer; count every candidate in a batch.')
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not math.isfinite(seconds):
        raise ValueError('Seconds must be finite.')
    if kind == 'video':
        positive_number(seconds, 'Total requested video seconds')
    elif seconds != 0:
        raise ValueError('Seconds are applicable only to video reservations.')
    auth = project.get('authorization', {})
    if auth.get('external_generation_allowed') is not True or not str(auth.get('permission_source') or '').strip():
        raise ValueError('External generation is not authorized. Record actual user permission first.')
    changed = copy.deepcopy(project)
    budget = changed['budget']
    increments = {KINDS[kind]: units}
    if kind == 'video':
        increments['video_seconds'] = seconds
    for key, amount in increments.items():
        cap, used = budget['caps'].get(key), budget['used'].get(key)
        if isinstance(cap, bool) or isinstance(used, bool) or not isinstance(cap, (int,float)) or not isinstance(used, (int,float)):
            raise ValueError(f'Invalid cap or used amount: {key}')
        if not math.isfinite(cap) or not math.isfinite(used) or cap < 0 or used < 0:
            raise ValueError(f'Invalid cap or used amount: {key}')
        if used + amount > cap + 1e-9:
            raise ValueError(f'Budget exceeded: {key}; used {used}, requested {amount}, cap {cap}.')
    for key, amount in increments.items():
        budget['used'][key] += amount
    budget['reservations'].append({'id': len(budget['reservations'])+1,
                                  'utc': datetime.now(timezone.utc).isoformat(),
                                  'kind': kind, 'units': units,
                                  'requested_video_seconds': seconds if kind == 'video' else 0,
                                  'status': 'reserved-counts-toward-cap'})
    return changed

def save_json(path: Path, obj: dict[str, Any], overwrite: bool = False) -> None:
    path = path.expanduser().resolve()
    if path.exists() and not overwrite:
        raise ValueError(f'File exists; refusing to overwrite: {path}')
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name+'.', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write('\n')
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    p = commands.add_parser('profile', help='Print only the selected profile; no other modes.')
    p.add_argument('--mode', default='normal')
    p = commands.add_parser('init', help='Create an intentionally incomplete production plan.')
    p.add_argument('--mode', default='normal'); p.add_argument('--topic', required=True)
    p.add_argument('--duration', type=float, default=30); p.add_argument('--language', default='follow user')
    p.add_argument('--reference', default=REFERENCE); p.add_argument('--out', type=Path, required=True)
    p = commands.add_parser('reserve', help='Reserve before an authorized external generation call.')
    p.add_argument('project', type=Path); p.add_argument('--kind', choices=list(KINDS), required=True)
    p.add_argument('--units', type=int, default=1); p.add_argument('--seconds', type=float, default=0)
    args = parser.parse_args()
    try:
        if args.command == 'profile':
            report = selected_profile(args.mode)
        elif args.command == 'init':
            plan = new_project(args.mode, args.topic, args.duration, args.language, args.reference)
            save_json(args.out, plan)
            report = {'file':str(args.out), **selected_profile(args.mode),
                      'status':'draft-needs-script-shots-and-review'}
        else:
            plan = json.loads(args.project.read_text(encoding='utf-8'))
            changed = reserve(plan, args.kind, args.units, args.seconds)
            save_json(args.project, changed, overwrite=True)
            report = {'reserved':changed['budget']['reservations'][-1],
                      'used':changed['budget']['used'], 'caps':changed['budget']['caps']}
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2

if __name__ == '__main__':
    raise SystemExit(main())
