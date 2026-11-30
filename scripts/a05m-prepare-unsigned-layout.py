"""Prepare non-installable payloads for the verified kernel; never modify AVB."""
from pathlib import Path
import argparse, csv
import struct, gzip, re, os, subprocess, tempfile, hashlib, json, io, tarfile, uuid, stat, sys
# Inputs are private local files; this tool produces NO flashable images.
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--base-dir", type=Path, required=True)
parser.add_argument("--kernel-dir", type=Path, required=True)
parser.add_argument("--work-dir", type=Path, required=True)
parser.add_argument("--erofs-bin-dir", type=Path, required=True)
parser.add_argument("--erofs-lib-dir", type=Path)
args = parser.parse_args()
base=args.base_dir.resolve()
k=args.kernel_dir.resolve()
work=args.work_dir.resolve()
if not __debug__:
    raise SystemExit("Do not run with Python optimization; validation must remain enabled")
if work.exists() and any(work.iterdir()):
    raise SystemExit("Use a new empty work directory; do not mix old and new files")
work.mkdir(parents=True, exist_ok=True)
# Verify the downloaded artifact manifest before consuming any payload.
for line in (k/'SHA256SUMS').read_text().splitlines():
    expected, name = line.split(None, 1)
    path = (k/name.strip().lstrip('*')).resolve()
    assert path.is_relative_to(k) and path.is_file()
    assert hashlib.sha256(path.read_bytes()).hexdigest()==expected, name
tools=args.erofs_bin_dir.resolve()
env=dict(os.environ)
if args.erofs_lib_dir:
    env['LD_LIBRARY_PATH']=str(args.erofs_lib_dir.resolve())
out=work/'unsigned-layout'
out.mkdir(exist_ok=True)
(out/'NOT-FLASHABLE.txt').write_text(
    'Unsigned preparation only. Not an installer. Do not flash these files. '
    'Independent trusted AVB signing and validation are required.\n')
verified=work/'verified'
verified.mkdir(exist_ok=True)
# Require the exact selected signed files from the build verification artifact.
with tarfile.open(k/'device-build-dist.tar.gz') as archive:
    archive.extractall(verified,filter='data')
selected=verified/'modules'
manifest={r['module']:r['sha256'] for r in csv.DictReader(
    (k/'selected-modules.tsv').open(), delimiter='\t')}
assert len(manifest)==448 and set(manifest)=={p.name for p in selected.glob('*.ko')}
for name, expected in manifest.items():
    assert hashlib.sha256((selected/name).read_bytes()).hexdigest()==expected, name
kernel=(k/'Image.gz').read_bytes()
assert (verified/'Image.gz').read_bytes()==kernel
cert=(verified/'signing_key.x509').read_bytes()
assert cert in gzip.decompress(kernel)
expected_base={
    'boot':'5a0fb046a2ed2df7f8f568b589b73331602778e5123bd36d413379f3ead0d5ce',
    'vendor_boot':'34cff3e053793dd84565b5aa2f430e5d5aa7c782bbd7e0139ac5a19e95b748f5',
    'system_dlkm':'d221ed84b69d83f56abc2e2e7d8a1b166820fe132e7d85156506f93126364b72',
    'vendor_dlkm':'64e8f63b6b30a3f6b2a2cfc6f1a3e9ce290cfa7d22196fdc75e7aa78b5be89e0',
}
for name,digest in expected_base.items():
    assert hashlib.sha256((base/(name+'.img')).read_bytes()).hexdigest()==digest, name
for name in ('system_dlkm','vendor_dlkm'):
    dest=work/(name+'-old')
    dest.mkdir(exist_ok=True)
    subprocess.run([str(tools/'fsck.erofs'),'--extract='+str(dest),
                    '--overwrite',str(base/(name+'.img'))],env=env,check=True)
def A(n,b=4096):return (n+b-1)//b*b
def pad(b,n=4096):return b.ljust(A(len(b),n),b'\0')
def sha(b):return hashlib.sha256(b).hexdigest()
def patchdep(data):
 lines=data.splitlines(keepends=True);changed=0
 for i,line in enumerate(lines):
  if b'/zram.ko:' in line:
   lhs,rhs=line.split(b':',1)
   old=rhs.split()
   new=[x for x in old if not x.endswith(b'/sec_mm.ko')]
   assert len(old)-len(new)==1
   lines[i]=lhs+b': '+b' '.join(new)+b'\n';changed+=1
 assert changed==1
 return b''.join(lines)
def original_boot():
 b=(base/'boot.img').read_bytes()
 assert b[:8]==b'ANDROID!' and struct.unpack_from('<I',b,40)[0]==4
 assert struct.unpack_from('<I',b,12)[0]==0 and struct.unpack_from('<I',b,1580)[0]==0
 h=bytearray(b[:4096]);struct.pack_into('<I',h,8,len(kernel))
 res=bytes(h)+pad(kernel)
 assert len(res)<len(b)
 (out/'boot.payload').write_bytes(res)
 print('boot payload',len(res),'partition',len(b))
def vendor_boot():
 b=(base/'vendor_boot.img').read_bytes();assert b[:8]==b'VNDRBOOT'
 r=struct.unpack_from('<I',b,24)[0];h,d=struct.unpack_from('<II',b,2096);ts,n,es,bc=struct.unpack_from('<IIII',b,2112)
 assert n==1 and es==108 and ts==108
 off=A(h)+A(r)+A(d)
 e=bytearray(b[off:off+es]);size,offset,typ=struct.unpack_from('<III',e);assert size==r and offset==0
 raw=gzip.decompress(b[A(h):A(h)+r]); pos=0;parts=[];mods=0;names=set()
 while raw[pos:pos+6] in (b'070701',b'070702'):
  magic=raw[pos:pos+6]
  fields=[int(raw[pos+6+8*j:pos+14+8*j],16) for j in range(13)]
  name=raw[pos+110:pos+110+fields[11]]
  k=A(pos+110+fields[11],4)
  data=raw[k:k+fields[6]];pos=A(k+fields[6],4)
  path=name.rstrip(b'\0').decode()
  if path.endswith('.ko'):
   basename=Path(path).name;assert basename not in names;names.add(basename)
   data=(selected/basename).read_bytes();mods+=1
  elif path.endswith('/modules.dep'):data=patchdep(data)
  fields[6]=len(data)
  if magic==b'070702':fields[12]=sum(data)&0xffffffff
  header=magic+b''.join(f'{v:08x}'.encode() for v in fields)
  parts.append(pad(header+name,4)+pad(data,4))
 assert not any(raw[pos:]) and mods==194
 compressed=gzip.compress(pad(b''.join(parts),512),compresslevel=9,mtime=0)
 header=bytearray(b[:A(h)]);struct.pack_into('<I',header,24,len(compressed));struct.pack_into('<I',e,0,len(compressed))
 dtb=b[A(h)+A(r):A(h)+A(r)+d]
 bootconf=b[off+A(ts):off+A(ts)+bc]
 res=bytes(header)+pad(compressed)+pad(dtb)+pad(bytes(e))+pad(bootconf)
 assert len(res)<len(b)
 (out/'vendor_boot.payload').write_bytes(res)
 print('vendor_boot payload',len(res),'partition',len(b),'modules',mods)
def metadata(image,path):
 b=image.read_bytes();meta,shared=struct.unpack_from('<II',b,1064)
 info=subprocess.check_output([str(tools/'dump.erofs'),'--path='+path,str(image)],text=True,env=env)
 nid=int(re.search(r'NID:\s*(\d+)',info)[1]);off=meta*4096+nid*32
 fmt,count,mode=struct.unpack_from('<HHH',b,off)
 if fmt&1:
  uid,gid,mtime,ns,nlink=struct.unpack_from('<IIQII',b,off+24)
  isz=64
 else:
  uid,gid=struct.unpack_from('<HH',b,off+24);mtime=struct.unpack_from('<Q',b,1048)[0];ns=struct.unpack_from('<I',b,1056)[0];nlink=struct.unpack_from('<H',b,off+6)[0];isz=32
 attrs={}
 if count:
  o=off+isz;end=o+12+(count-1)*4;sc=b[o+4]
  def parse(at):
   n,i,v=struct.unpack_from('<BBH',b,at)
   assert i==6, (path,i)
   key=b[at+4:at+4+n];value=b[at+4+n:at+4+n+v]
   assert key==b'selinux'
   attrs['security.selinux']=value.decode()
   return A(at+4+n+v,4)
  for j in range(sc):parse(shared*4096+struct.unpack_from('<I',b,o+12+4*j)[0]*4)
  o+=12+4*sc
  while o<end:o=parse(o)
  assert o==end
 return mode,uid,gid,mtime,ns,nlink,attrs
def dlkm(part,expected):
 original=(base/(part+'.img'));root=work/(part+'-old')
 entries=[root,*sorted(root.rglob('*'))]
 wanted={};contexts=[];mods=0
 with tarfile.open(work/(part+'.tar'),'w',format=tarfile.PAX_FORMAT) as t:
  for p in entries:
   path='/'+p.relative_to(root).as_posix().removeprefix('.')
   md=metadata(original,path);wanted[path]=md
   mode,uid,gid,mtime,ns,nlink,attrs=md
   assert ns==0
   ti=tarfile.TarInfo(path.lstrip('/') or '.')
   ti.mode=stat.S_IMODE(mode);ti.uid=uid;ti.gid=gid;ti.mtime=mtime
   if attrs:
    ti.pax_headers={'SCHILY.xattr.'+k:v for k,v in attrs.items()}
   if p.is_dir():
    assert stat.S_ISDIR(mode);ti.type=tarfile.DIRTYPE;t.addfile(ti)
   else:
    assert stat.S_ISREG(mode) and nlink==1
    data=p.read_bytes()
    if p.name.endswith('.ko'):data=(selected/p.name).read_bytes();mods+=1
    elif p.name=='modules.dep' and part=='vendor_dlkm':data=patchdep(data)
    ti.size=len(data);t.addfile(ti,io.BytesIO(data))
 assert mods==expected
 target=out/(part+'.erofs')
 b=original.read_bytes()
 args=[str(tools/'mkfs.erofs'),'-zlz4hc,12','-C262144','-Eztailpacking','-T'+str(struct.unpack_from('<Q',b,1048)[0]),'-U'+str(uuid.UUID(bytes=b[1072:1088])),'--tar=f',str(target),str(work/(part+'.tar'))]
 result=subprocess.run(args,env=env,capture_output=True,text=True)
 if result.returncode:raise RuntimeError(result.stdout+'\n'+result.stderr)
 subprocess.run([str(tools/'fsck.erofs'),str(target)],env=env,check=True)
 failed=[]
 for path,md in wanted.items():
  new=metadata(target,path)
  if new!=md:failed.append((path,md,new))
 if failed:raise RuntimeError(f'{part} metadata mismatch: {failed[:3]}')
 dest=work/(part+'-roundtrip');dest.mkdir(exist_ok=True)
 subprocess.run([str(tools/'fsck.erofs'),'--extract='+str(dest),'--overwrite',str(target)],env=env,check=True)
 files=list(dest.rglob('*.ko'));assert len(files)==expected
 for p in files:assert p.read_bytes()==(selected/p.name).read_bytes()
 # all non-module files must round-trip, except the known dependency update
 for p in root.rglob('*'):
  if not p.is_file() or p.name.endswith('.ko'):continue
  b=p.read_bytes()
  if p.name=='modules.dep' and part=='vendor_dlkm':b=patchdep(b)
  assert (dest/p.relative_to(root)).read_bytes()==b,p
 print(part,'payload',target.stat().st_size,'partition',original.stat().st_size,'modules',mods,'metadata exact')
original_boot()
vendor_boot()
dlkm('system_dlkm',75)
dlkm('vendor_dlkm',197)
report = dict(
    status="UNSIGNED_LAYOUT_ONLY",
    flashable=False,
    kernel_sha256=sha(kernel),
    device_build_dist_sha256=sha((k/'device-build-dist.tar.gz').read_bytes()),
    payloads={p.name:{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
              for p in out.iterdir() if p.suffix in ('.payload','.erofs')},
    remaining="Trusted AVB signing and recovery/device validation required")
(out/'layout-report.json').write_text(json.dumps(report,indent=2)+'\n')
print('NOT FLASHABLE: payload-only files, not signed against ROM AVB chain.')
