#!/usr/bin/env python3
"""Validate the working storyboard contract; not truth, beauty, audio or playback."""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path
from typing import Any
from contrast import contrast
from project import normalize_mode, load_config, KINDS

def finite_number(x: Any) -> bool:
    return not isinstance(x,bool) and isinstance(x,(float,int)) and math.isfinite(x)

def integer(x: Any) -> bool:
    return not isinstance(x,bool) and isinstance(x,int)

def validate(p: dict[str, Any]) -> dict[str, Any]:
    errors, warnings = [], []
    if not isinstance(p,dict): return {'passed':False,'errors':['Project must be an object.'],'warnings':[]}
    try:
        mode=normalize_mode(p.get('mode'))
    except (ValueError, AttributeError):
        errors.append('Invalid mode.'); mode='normal'
    default=load_config()['modes'][mode]
    out=p.get('output',{})
    if (out.get('width'),out.get('height')) not in [(1080,1920),(1920,1080)]:
        errors.append('Full HD floor requires 1080x1920 or explicitly requested 1920x1080.')
    if out.get('fps') != 30: errors.append('This package defaults to 30 fps; document a separate explicit override before changing it.')
    for field,value in {'video_codec':'h264','pixel_format':'yuv420p','audio_codec':'aac','audio_sample_rate':48000}.items():
        if out.get(field)!=value: errors.append(f'Output {field} must be {value} under this contract.')
    total=out.get('duration_frames')
    if not integer(total) or total<1: errors.append('duration_frames must be a positive integer.'); total=0
    if not str(p.get('hook','')).strip(): errors.append('A selected truthful hook is required.')
    if not str(p.get('payoff','')).strip(): errors.append('The hook needs an explicit payoff.')
    ref=p.get('reference',{})
    if ref.get('status') not in ('unverified','verified','not-requested'):
        errors.append('Invalid reference status.')
    observations=ref.get('observations',[])
    if ref.get('status')=='verified':
        if not ref.get('video_inspected'): errors.append('Verified reference requires actual video inspection.')
        if not observations: errors.append('Verified reference requires evidence records.')
        if not ref.get('audio_inspected'): warnings.append('Reference sound remains unverified; do not match sound as observed.')
    if not isinstance(observations,list):
        errors.append('reference.observations must be a list.'); observations=[]
    for i,o in enumerate(observations):
        if not isinstance(o,dict): errors.append(f'Observation {i} must be an object.'); continue
        if o.get('status') not in ('observed','proposed','unknown'): errors.append(f'Observation {i}: invalid status.')
        if o.get('status')=='observed' and not all(o.get(k) for k in ('finding','evidence','modality')):
            errors.append(f'Observation {i}: observed findings need evidence and modality.')
    style=p.get('style',{})
    for pair in style.get('text_pairs',[]):
        try:
            if contrast(pair['foreground'],pair['background'])<4.5: errors.append('Text colour pair below 4.5:1 house floor.')
        except (ValueError,KeyError,TypeError): errors.append('Invalid text colour pair.')
    shots=p.get('shots',[])
    if not isinstance(shots,list): errors.append('shots must be a list.'); shots=[]
    if not shots: errors.append('No storyboard shots yet; initialized plans are intentionally incomplete.')
    expected=0; ids=set(); setups=set()
    for i,s in enumerate(shots):
        if not isinstance(s,dict): errors.append(f'Shot {i} must be an object.'); continue
        sid=s.get('id'); start=s.get('start_frame'); end=s.get('end_frame')
        if not sid or sid in ids: errors.append(f'Shot {i}: missing or duplicate ID.')
        ids.add(str(sid))
        if not integer(start) or not integer(end) or start<0 or end<=start:
            errors.append(f'Shot {sid}: invalid integer frame bounds.'); continue
        if start!=expected: errors.append(f'Shot {sid}: gap/overlap; expected start {expected}, got {start}.')
        expected=end
        if end>total: errors.append(f'Shot {sid}: exceeds duration.')
        for field in ('purpose','visual_action','camera','transition'):
            if not str(s.get(field,'')).strip(): errors.append(f'Shot {sid}: missing {field}.')
        if s.get('setup_id'): setups.add(s['setup_id'])
        if style.get('character_present'):
            if not style.get('character_master_asset'):
                errors.append('Character needs a stable master asset or an explicitly pending master asset identifier.')
            for field in ('emotion','gaze','gesture','delivery'):
                if not str(s.get(field,'')).strip(): errors.append(f'Shot {sid}: missing character direction {field}.')
        pauses=s.get('pause_after_ms',0)
        if not finite_number(pauses) or pauses<0: errors.append(f'Shot {sid}: pause_after_ms must be nonnegative.')
        caps=s.get('captions',[])
        if not isinstance(caps,list): errors.append(f'Shot {sid}: captions must be a list.'); caps=[]
        cap_end=start
        for c in caps:
            if not isinstance(c,dict): errors.append(f'Shot {sid}: invalid caption.'); continue
            cs,ce=c.get('start_frame'),c.get('end_frame')
            if not integer(cs) or not integer(ce) or not (start<=cs<ce<=end):
                errors.append(f'Shot {sid}: caption outside shot or invalid bounds.')
            elif cs<cap_end: errors.append(f'Shot {sid}: overlapping captions.')
            else: cap_end=ce
            if not str(c.get('text','')).strip(): errors.append(f'Shot {sid}: empty caption.')
        if out.get('audio_required') and s.get('spoken_text') and not s.get('delivery'):
            errors.append(f'Shot {sid}: spoken text needs delivery direction.')
    if shots and expected!=total: errors.append('Shots do not cover the full output timeline.')
    if len(setups)>default['unique_setups_max']: errors.append('Unique setups exceed the mode ceiling.')
    budget=p.get('budget',{}); caps=budget.get('caps',{}); used=budget.get('used',{})
    for key,limit in default['generation_caps'].items():
        cap,u=caps.get(key),used.get(key)
        if not finite_number(cap) or not finite_number(u) or cap<0 or u<0:
            errors.append(f'Invalid budget field: {key}.'); continue
        if cap>limit and not budget.get('override_authorization'):
            errors.append(f'Cap {key} exceeds mode without recorded explicit budget authorization.')
        if u>cap+1e-9: errors.append(f'Exceeded budget: {key}.')
    ledger={key:0 for key in default['generation_caps']}
    reservations=budget.get('reservations',[])
    if not isinstance(reservations,list): errors.append('Budget reservations must be a list.'); reservations=[]
    for r in reservations:
        if not isinstance(r,dict): errors.append('Invalid reservation record.'); continue
        kind=r.get('kind'); units=r.get('units'); seconds=r.get('requested_video_seconds',0)
        if kind not in KINDS or not integer(units) or units<1:
            errors.append('Invalid reserved candidate count.'); continue
        ledger[KINDS[kind]]+=units
        if kind=='video':
            if not finite_number(seconds) or seconds<=0: errors.append('Reserved video needs positive requested seconds.')
            else: ledger['video_seconds']+=seconds
        elif seconds!=0: errors.append('Non-video reservation cannot consume video seconds.')
    for key,amount in ledger.items():
        if finite_number(used.get(key)) and abs(used[key]-amount)>1e-7:
            errors.append(f'Budget ledger mismatch: {key}.')
    if any(ledger.values()):
        auth=p.get('authorization',{})
        if auth.get('external_generation_allowed') is not True or not auth.get('permission_source'):
            errors.append('Reserved external generation lacks recorded authorization.')
    if p.get('timing_basis') not in ('estimated','audio-aligned','music-aligned','visual-timing-locked'):
        errors.append('Invalid timing basis.')
    if p.get('timing_basis')=='estimated': warnings.append('Timing is estimated, not aligned to final media.')
    status=p.get('delivery_status')
    if status not in ('final','rendered-unreviewed','preview','production-package'):
        errors.append('Invalid delivery status.')
    if status=='final':
        if p.get('timing_basis')=='estimated': errors.append('A final cannot retain estimated timing.')
        for key,value in p.get('review',{}).items():
            allowed_na = (key == 'audio_listening' and not out.get('audio_required')) or (key == 'identity_and_hands' and not style.get('character_present')) or (key == 'captions' and not any(s.get('spoken_text') for s in shots))
            if value != 'pass' and not (value == 'not-applicable' and allowed_na):
                errors.append(f'Final delivery has incomplete review: {key}.')
        required={'visual_playback','audio_listening','captions','identity_and_hands','facts_and_rights','technical_export'}
        if not required.issubset(p.get('review',{})): errors.append('Final delivery lacks required review records.')
        if not p.get('final_file'): errors.append('Final delivery needs a real final_file path (existence checked separately).')
    return {'passed':not errors, 'scope':'storyboard and ledger structure only; not media inspection',
            'errors':errors,'warnings':warnings}

def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('project',type=Path)
    args=parser.parse_args()
    try:
        result=validate(json.loads(args.project.read_text(encoding='utf-8')))
    except (OSError,ValueError,TypeError,AttributeError,KeyError) as exc:
        result={'passed':False,'errors':[f'Invalid or unreadable project: {exc}'],'warnings':[]}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result['passed'] else 1
if __name__=='__main__': raise SystemExit(main())
