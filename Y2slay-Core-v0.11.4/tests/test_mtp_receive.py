"""Exercise the real MTP SendObject handler with fragmented USB/disk faults."""
import hashlib,os,subprocess,tempfile,unittest
from pathlib import Path
from test_core import BASE
class MTPReceiveTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory();cls.exe=Path(cls.temp.name)/'receiver'
  subprocess.run(['cc','-O2','-I'+str(BASE/'vendor/umtprd/inc'),str(BASE/'tests/mtp_receive_harness.c'),'-lpthread','-o',str(cls.exe)],check=True)
 @classmethod
 def tearDownClass(cls):cls.temp.cleanup()
 def run_receive(self,mode,length=65537):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);d=Path(tmp.name);p=d/'Destination.gba';p.write_bytes(b'previous-good-file');r=subprocess.check_output([str(self.exe),str(p),str(mode),str(length)],text=True,timeout=60);response=int(r.split()[0]);self.assertFalse(list(d.glob('.y2slay-mtp-*')));return response,p
 def test_fragments_not_mistaken_for_end_of_file(self):
  for n in (0,1,511,512,8192,16384,65537,1048577):
   with self.subTest(size=n):
    response,p=self.run_receive(0,n);self.assertEqual(response,0x2001);expected=bytes(range(251))*(n//251)+bytes(range(n%251));self.assertEqual(hashlib.sha256(p.read_bytes()).digest(),hashlib.sha256(expected).digest())
 def test_interrupted_usb_read_retries(self):
  response,p=self.run_receive(1);self.assertEqual(response,0x2001);self.assertEqual(p.stat().st_size,65537)
 def test_partial_writes_and_eintr_retry_without_lost_bytes(self):
  response,p=self.run_receive(2);self.assertEqual(response,0x2001);self.assertEqual(p.read_bytes(),bytes(range(251))*(65537//251)+bytes(range(65537%251)))
 def test_disk_full_does_not_acknowledge_or_destroy_previous_file(self):
  response,p=self.run_receive(3);self.assertEqual(response,0x2007);self.assertEqual(p.read_bytes(),b'previous-good-file')
 def test_early_eof_is_rejected_and_previous_file_survives(self):
  response,p=self.run_receive(4);self.assertEqual(response,0x2007);self.assertEqual(p.read_bytes(),b'previous-good-file')
 def test_cancel_preserves_previous_file(self):
  response,p=self.run_receive(5);self.assertNotEqual(response,0x2001);self.assertEqual(p.read_bytes(),b'previous-good-file')
 def test_flush_failure_does_not_publish(self):
  response,p=self.run_receive(6);self.assertEqual(response,0x2007);self.assertEqual(p.read_bytes(),b'previous-good-file')
 def test_outgoing_usb_short_writes_and_errors(self):
  binary=Path(self.temp.name)/'usb-writer';subprocess.run(['cc','-O2','-I'+str(BASE/'vendor/umtprd/inc'),str(BASE/'tests/mtp_usb_write_harness.c'),'-o',str(binary)],check=True);subprocess.run([str(binary)],check=True,timeout=5)

 def test_large_binary_upload_is_complete_and_hash_identical(self):
  n=660*1024*1024+7;response,p=self.run_receive(7,n);self.assertEqual(response,0x2001);self.assertEqual(p.stat().st_size,n)
  expected=hashlib.sha256();pattern=bytes(range(251))*4096;remaining=n
  while remaining:
   block=pattern[:min(remaining,len(pattern))];expected.update(block);remaining-=len(block)
  actual=hashlib.sha256()
  with p.open('rb') as f:
   for block in iter(lambda:f.read(1048576),b''):actual.update(block)
  self.assertEqual(actual.digest(),expected.digest())
 def test_fragmented_metadata_and_command_headers(self):
  binary=Path(self.temp.name)/'packet-reader';subprocess.run(['cc','-O2','-I'+str(BASE/'vendor/umtprd/inc'),str(BASE/'tests/mtp_packet_harness.c'),'-o',str(binary)],check=True);subprocess.run([str(binary)],check=True,timeout=5)

 def test_sequential_containers(self):
  binary=Path(self.temp.name)/'sequence';subprocess.run(['cc','-O2','-I'+str(BASE/'vendor/umtprd/inc'),str(BASE/'tests/mtp_sequence_harness.c'),'-o',str(binary)],check=True);subprocess.run([str(binary)],check=True,timeout=5)
