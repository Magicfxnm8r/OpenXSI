"""Installed Windows outline fonts, including per-user fonts and collection faces."""
from pathlib import Path
import os,struct,hashlib
CATALOG={};ENUM=[];READY=False

def u16(data,offset):return struct.unpack_from('>H',data,offset)[0]
def u32(data,offset):return struct.unpack_from('>I',data,offset)[0]

def tables(data,offset):
 count=u16(data,offset+4)
 return {data[pos:pos+4]:(u32(data,pos+8),u32(data,pos+12)) for pos in range(offset+12,offset+12+16*count,16)}

def metadata(data,offset):
 tab=tables(data,offset);start,length=tab[b'name'];count=u16(data,start+2);strings=start+u16(data,start+4);names={}
 for n in range(count):
  at=start+6+12*n;platform,encoding,language,key,size,relative=struct.unpack_from('>6H',data,at)
  if key not in {1,2,16,17}:continue
  raw=data[strings+relative:strings+relative+size]
  try:value=raw.decode('utf-16-be' if platform in {0,3} else 'mac_roman').strip('\0 ')
  except UnicodeError:continue
  rank=3 if platform==3 and language in {0x409,0} else 2 if platform==0 else 1
  if value and (key not in names or rank>names[key][0]):names[key]=(rank,value)
 family=names.get(16,names.get(1,(0,'')))[1];style=names.get(17,names.get(2,(0,'Regular')))[1]
 bits=u16(data,tab[b'head'][0]+44) if b'head' in tab else 0
 return family,style,bool(bits&1),bool(bits&2)

def font_files():
 roots=[Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts',Path(os.environ.get('LOCALAPPDATA',''))/'Microsoft/Windows/Fonts'];paths=set()
 try:
  import winreg
  for hive in [winreg.HKEY_LOCAL_MACHINE,winreg.HKEY_CURRENT_USER]:
   try:
    with winreg.OpenKey(hive,r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts') as key:
     for i in range(winreg.QueryInfoKey(key)[1]):
      _,value,_=winreg.EnumValue(key,i)
      if isinstance(value,str):
       p=Path(value)
       if p.is_absolute():paths.add(p)
       else:
        for root in roots:paths.add(root/p)
   except OSError:pass
 except ImportError:pass
 for root in roots:
  if root.is_dir():paths.update(root.iterdir())
 return sorted((p for p in paths if p.is_file() and p.suffix.lower() in {'.ttf','.otf','.ttc','.otc'}),key=lambda p:str(p).casefold())

def installed(refresh=False):
 global READY
 if READY and not refresh:return CATALOG
 CATALOG.clear();ENUM.clear()
 for path in font_files():
  try:
   data=path.read_bytes();offsets=[u32(data,12+4*i) for i in range(u32(data,8))] if data[:4]==b'ttcf' else [0]
   for index,offset in enumerate(offsets):
    family,style,bold,italic=metadata(data,offset)
    if not family:continue
    label=family if style.casefold() in {'regular','normal','roman','book'} else family+' — '+style
    entry=dict(path=str(path),index=index,offset=offset,family=family,style=style,bold=bold,italic=italic)
    if label in CATALOG:continue
    CATALOG[label]=entry
  except (OSError,ValueError,KeyError,struct.error,IndexError):continue
 for label in sorted(CATALOG,key=str.casefold):ENUM.append((label,label,CATALOG[label]['path']))
 READY=True;return CATALOG

def standalone(entry):
 path=Path(entry['path']);data=path.read_bytes()
 if data[:4]!=b'ttcf':return path
 # Blender loads a collection's first face. Extract the selected face so every
 # installed collection member can be selected independently.
 offset=entry['offset'];tab=tables(data,offset);count=len(tab);directory=bytearray(data[offset:offset+12]);result=bytearray();position=12+16*count;head=None
 for tag,(start,length) in sorted(tab.items()):
  payload=bytearray(data[start:start+length])
  if tag==b'head':payload[8:12]=b'\0'*4;head=position
  payload.extend(b'\0'*((-len(payload))%4));checksum=sum(struct.unpack('>'+str(len(payload)//4)+'I',payload))&0xffffffff
  directory.extend(struct.pack('>4sIII',tag,checksum,position,length));result.extend(payload);position+=len(payload)
 result=directory+result
 if head is not None:struct.pack_into('>I',result,head+8,(0xB1B0AFBA-sum(struct.unpack('>'+str(len(result)//4)+'I',result)))&0xffffffff)
 cache=Path(__file__).resolve().parent/'profile/font-cache';cache.mkdir(parents=True,exist_ok=True);target=cache/(hashlib.sha256(result).hexdigest()+('.otf' if result[:4]==b'OTTO' else '.ttf'))
 if not target.exists():target.write_bytes(result)
 return target

def resolve(name,bold=False,italic=False):
 entries=installed();entry=entries.get(name)
 if not entry:return Path(name) if Path(name).is_file() else None
 if bold or italic:
  # Keep the explicitly selected face if no corresponding styled face exists.
  matches=[e for e in entries.values() if e['family']==entry['family'] and e['bold']==bold and e['italic']==italic]
  if matches:entry=min(matches,key=lambda e:(len(e['style']),e['style']))
 return standalone(entry)
