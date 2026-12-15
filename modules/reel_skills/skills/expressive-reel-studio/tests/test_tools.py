"""Local utility tests. They do not test Claude activation or subjective video quality."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from project import normalize_mode, selected_profile, new_project, reserve, save_json
from contrast import contrast
from validate_project import validate
from check_export import evaluate_probe

def authorized(mode='low'):
 p=new_project(mode,'Test')
 p['authorization']={'external_generation_allowed':True,'permission_source':'Test fixture only'}
 return p

def example():
 return json.loads((ROOT/'examples/fictional-normal.json').read_text(encoding='utf-8'))

def probe():
 return {'format':{'duration':'1.0','format_name':'mov,mp4,m4a,3gp,3g2,mj2'},'streams':[
 {'codec_type':'video','codec_name':'h264','width':1080,'height':1920,'pix_fmt':'yuv420p',
  'avg_frame_rate':'30/1','r_frame_rate':'30/1','sample_aspect_ratio':'1:1'},
 {'codec_type':'audio','codec_name':'aac','sample_rate':'48000','channels':2}]}

class ModeTests(unittest.TestCase):
 def test_default_normal(self): self.assertEqual(normalize_mode(None),'normal')
 def test_case_insensitive(self): self.assertEqual(normalize_mode('  BeSt '),'best')
 def test_invalid_mode(self):
  with self.assertRaises(ValueError): normalize_mode('premium')
 def test_same_floor_every_mode(self):
  floors=[selected_profile(m)['quality_floor'] for m in ('low','normal','best')]
  self.assertEqual(floors[0],floors[1]); self.assertEqual(floors[1],floors[2])
  self.assertEqual((floors[0]['width'],floors[0]['height']),(1080,1920))
 def test_one_profile_only(self):
  p=selected_profile('low'); self.assertNotIn('modes',p); self.assertEqual(p['profile']['label'],'Low')
 def test_empty_topic(self):
  with self.assertRaises(ValueError): new_project('low',' ')
 def test_invalid_durations(self):
  for d in (0,-1,float('nan'),float('inf'),True):
   with self.subTest(duration=d),self.assertRaises(ValueError): new_project('low','Test',d)
 def test_caps_do_not_scale_with_duration(self):
  self.assertEqual(new_project('low','Test',30)['budget']['caps'],new_project('low','Test',120)['budget']['caps'])
 def test_refuse_overwrite(self):
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'a.json';save_json(path,{'a':1})
   with self.assertRaises(ValueError): save_json(path,{'a':2})
   self.assertEqual(json.loads(path.read_text()),{'a':1})

class BudgetTests(unittest.TestCase):
 def test_permission_required(self):
  with self.assertRaises(ValueError): reserve(new_project('low','Test'),'image',1)
 def test_permission_source_required(self):
  p=authorized();p['authorization']['permission_source']=None
  with self.assertRaises(ValueError): reserve(p,'image',1)
 def test_success_and_no_input_mutation(self):
  p=authorized();q=reserve(p,'image',1)
  self.assertEqual(p['budget']['used']['image_candidates'],0)
  self.assertEqual(q['budget']['used']['image_candidates'],1)
 def test_batch_consumes_every_candidate(self):
  q=reserve(authorized(),'image',2)
  self.assertEqual(q['budget']['used']['image_candidates'],2)
 def test_overrun_rejected(self):
  p=reserve(authorized(),'image',2);before=copy.deepcopy(p)
  with self.assertRaises(ValueError): reserve(p,'image',1)
  self.assertEqual(p,before)
 def test_video_time_required(self):
  with self.assertRaises(ValueError): reserve(authorized(),'video',1)
 def test_video_time_cap(self):
  with self.assertRaises(ValueError): reserve(authorized(),'video',1,13)
 def test_video_budget_accumulates(self):
  q=reserve(authorized(),'video',2,12)
  self.assertEqual(q['budget']['used']['video_candidates'],2)
  self.assertEqual(q['budget']['used']['video_seconds'],12)
 def test_seconds_only_for_video(self):
  with self.assertRaises(ValueError): reserve(authorized(),'image',1,2)
 def test_invalid_units(self):
  for units in (0,-1,True,1.5):
   with self.subTest(units=units),self.assertRaises(ValueError): reserve(authorized(),'image',units)
 def test_zero_music_cap(self):
  with self.assertRaises(ValueError): reserve(authorized(),'music',1)

class PlanTests(unittest.TestCase):
 def test_complete_example_passes_as_plan(self): self.assertTrue(validate(example())['passed'])
 def test_initialized_draft_incomplete(self): self.assertFalse(validate(new_project('low','Test'))['passed'])
 def test_low_resolution_rejected(self):
  p=example();p['output']['width']=720;self.assertFalse(validate(p)['passed'])
 def test_gap_rejected(self):
  p=example();p['shots'][1]['start_frame']+=1;self.assertFalse(validate(p)['passed'])
 def test_overlap_rejected(self):
  p=example();p['shots'][1]['start_frame']-=1;self.assertFalse(validate(p)['passed'])
 def test_reference_claim_needs_evidence(self):
  p=example();p['reference']['status']='verified';self.assertFalse(validate(p)['passed'])
 def test_false_observation_rejected(self):
  p=example();p['reference']['observations']=[{'status':'observed','finding':'A colour'}]
  self.assertFalse(validate(p)['passed'])
 def test_final_cannot_be_unreviewed(self):
  p=example();p['delivery_status']='final';self.assertFalse(validate(p)['passed'])
 def test_budget_ledger_mismatch(self):
  p=example();p['budget']['used']['image_candidates']=1;self.assertFalse(validate(p)['passed'])
 def test_recorded_budget_valid(self):
  p=example();p['authorization']={'external_generation_allowed':True,'permission_source':'Fixture'}
  p=reserve(p,'image',1);self.assertTrue(validate(p)['passed'])
 def test_bad_caption_range(self):
  p=example();p['shots'][0]['captions']=[{'start_frame':0,'end_frame':300,'text':'Caption'}]
  self.assertFalse(validate(p)['passed'])
 def test_actor_needs_emotion(self):
  p=example();p['shots'][0]['emotion']='';self.assertFalse(validate(p)['passed'])
 def test_counterfeit_cap_increase(self):
  p=example();p['budget']['caps']['image_candidates']=99;self.assertFalse(validate(p)['passed'])

class ContrastTests(unittest.TestCase):
 def test_black_white_21(self): self.assertAlmostEqual(contrast('#000000','#FFFFFF'),21)
 def test_equal_colour_one(self): self.assertAlmostEqual(contrast('#123456','#123456'),1)
 def test_default_pair_passes(self): self.assertGreaterEqual(contrast('#202329','#F7F3EA'),4.5)
 def test_bad_hex(self):
  with self.assertRaises(ValueError): contrast('cream','#FFFFFF')

class ExportTests(unittest.TestCase):
 def test_valid_metadata(self): self.assertTrue(evaluate_probe(probe())['passed'])
 def test_low_resolution(self):
  p=probe();p['streams'][0]['width']=720;self.assertFalse(evaluate_probe(p)['passed'])
 def test_missing_audio(self):
  p=probe();p['streams']=p['streams'][:1];self.assertFalse(evaluate_probe(p)['passed'])
 def test_intentionally_silent(self):
  p=probe();p['streams']=p['streams'][:1];self.assertTrue(evaluate_probe(p,require_audio=False)['passed'])
 def test_rotation_flag(self):
  p=probe();p['streams'][0]['side_data_list']=[{'rotation':90}];self.assertFalse(evaluate_probe(p)['passed'])
 def test_wrong_fps(self):
  p=probe();p['streams'][0]['avg_frame_rate']='15/1';self.assertFalse(evaluate_probe(p)['passed'])
 def test_bad_rate_no_crash(self):
  p=probe();p['streams'][0]['avg_frame_rate']='0/0';self.assertFalse(evaluate_probe(p)['passed'])
 def test_zero_duration(self):
  p=probe();p['format']['duration']='0';self.assertFalse(evaluate_probe(p)['passed'])

if __name__=='__main__':unittest.main()
