import importlib.util,os,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from test_core import BASE
spec=importlib.util.spec_from_file_location('psx',BASE/'overlay/usr/share/y2slay/psx_session.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class PSXTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name);self.folder=self.root/'roms/PSX/Game';self.folder.mkdir(parents=True);(self.folder/'track.bin').write_bytes(b'disc');(self.folder/'Game.cue').write_text('FILE "track.bin" BINARY\n TRACK 01 MODE2/2352\n INDEX 01 00:00:00\n');self.binary=self.root/'pcsx4all';self.binary.write_text('#!/bin/sh\n');self.binary.chmod(0o755)
 def tearDown(self):self.t.cleanup()
 def test_cue_tracks_hidden_and_chd_detected(self):
  (self.folder/'Another.chd').write_bytes(b'disc');self.assertEqual(set(m.catalog(self.root)),{'roms/PSX/Game/Game.cue','roms/PSX/Game/Another.chd'})
 def test_track_escape_and_link_refused(self):
  p=self.folder/'bad.cue';p.write_text('FILE "../escape.bin" BINARY\n')
  with self.assertRaises(ValueError):m.cue_tracks(p,self.root)
  (self.folder/'linked.bin').symlink_to(self.folder/'track.bin');p.write_text('FILE "linked.bin" BINARY\n')
  with self.assertRaises(ValueError):m.cue_tracks(p,self.root)
 def test_launch_states_bound_to_track_bytes_and_cards_stable(self):
  calls=[]
  def invoke(cmd,**kw):calls.append((cmd,kw));return SimpleNamespace(returncode=0)
  with patch.dict(os.environ,{},clear=True):
   self.assertEqual(m.launch(self.root,'roms/PSX/Game/Game.cue',self.binary,invoke,lambda s:None),0)
   state=calls[-1][1]['env']['Y2SLAY_MANUAL_STATE'];home=calls[-1][1]['env']['HOME'];(self.folder/'track.bin').write_bytes(b'changed')
   m.launch(self.root,'roms/PSX/Game/Game.cue',self.binary,invoke,lambda s:None)
  self.assertNotEqual(state,calls[-1][1]['env']['Y2SLAY_MANUAL_STATE']);self.assertEqual(home,calls[-1][1]['env']['HOME']);self.assertEqual(calls[0][0][1],'-iso');self.assertNotIn('Y2SLAY_MEDIA_COMMANDS',calls[0][1]['env'])
 def test_symlink_save_directory_rejected(self):
  (self.root/'saves').symlink_to(self.folder)
  with patch.dict(os.environ,{},clear=True),self.assertRaises(ValueError):m.launch(self.root,'roms/PSX/Game/Game.cue',self.binary,lambda *a,**k:None,lambda s:None)

 def test_broker_routes_psx_and_rejects_linked_disc(self):
  from test_games import broker
  pilot=self.root/'pilot';(pilot/'psx').mkdir(parents=True);(pilot/'psx/pcsx4all').write_bytes(self.binary.read_bytes());(pilot/'psx/pcsx4all').chmod(0o755)
  req=self.root/'req';req.write_text('roms/PSX/Game/Game.cue\n');calls=[]
  def invoke(cmd,**kw):calls.append((cmd,kw));return SimpleNamespace(returncode=0)
  with patch.dict(os.environ,{'Y2SLAY_PSX_SCREENSHOT':'/tmp/unwanted'},clear=True),patch.object(m.os,'sync'):
   self.assertEqual(broker.run_game(self.root,req,invoke=invoke,pilot_directory=pilot),0)
  self.assertNotIn('Y2SLAY_PSX_SCREENSHOT',calls[0][1]['env'])
  req.write_text('roms/PSX/Game/link.chd\n');(self.folder/'link.chd').symlink_to(self.folder/'track.bin')
  self.assertEqual(broker.run_game(self.root,req,invoke=invoke,pilot_directory=pilot),1);self.assertEqual(len(calls),1)
 def test_psx_and_gb_same_title_do_not_collide(self):
  from test_games import broker
  gb=self.root/'roms/GB';gb.mkdir();(gb/'Game.gb').write_bytes(b'gb');req=self.root/'req';req.write_text('roms/GB/Game.gb\n');opk=self.root/'gambatte.opk';opk.touch()
  with patch.object(m.os,'sync'),patch.dict(os.environ,{},clear=True):
   self.assertEqual(broker.run_game(self.root,req,runner='/bin/true',gambatte=opk,invoke=lambda *a,**k:SimpleNamespace(returncode=0)),0)

 def test_psx_library_and_favourites_have_separate_tabs(self):
  from test_library import LibraryTests
  t=LibraryTests();t.setUp()
  try:
   (t.d/'games').write_text('roms/PSX/Demo.chd\nroms/RPG/Demo\n')
   t.lua("local L=require('library');local g=L.lines('games');local p=L.gamePrefs('game-collection.tsv');L.ensureGames(p,g);p.entries[g[1]].fav=true;assert(#L.games(g,5,p)==1 and L.games(g,5,p)[1].sub=='PlayStation');assert(#L.games(g,6,p)==1 and L.games(g,6,p)[1].sub=='RPG Maker 2000 / 2003');assert(#L.games(g,7,p)==1 and L.games(g,7,p)[1].rom==g[1])")
  finally:t.tearDown()
