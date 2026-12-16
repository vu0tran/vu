"""Assemble a universal macOS bundle from two Mach-O executables, without Xcode."""
from pathlib import Path

import struct, plistlib, sys
from PIL import Image
out=Path('Mosaic.app/Contents')
(out/'MacOS').mkdir(parents=True,exist_ok=True)
(out/'Resources').mkdir(exist_ok=True)
meta=dict(CFBundleName='Mosaic',CFBundleDisplayName='Mosaic',CFBundleIdentifier='dev.vutran.mosaic',
          CFBundleExecutable='Mosaic',CFBundlePackageType='APPL',CFBundleShortVersionString='1.1',
          CFBundleVersion='2',LSMinimumSystemVersion='12.0',LSUIElement=True,
          CFBundleIconFile='Mosaic.icns',NSHighResolutionCapable=True,
          NSDocumentsFolderUsageDescription='Measure files in Documents for the local storage map.',
          NSDownloadsFolderUsageDescription='Measure files in Downloads for the local storage map.',
          NSDesktopFolderUsageDescription='Measure files on the Desktop for the local storage map.',
          NSRemovableVolumesUsageDescription='Map files on the selected removable volume.',
          NSNetworkVolumesUsageDescription='Map files on the selected network volume.')
(out/'Info.plist').write_bytes(plistlib.dumps(meta))
im=Image.open(sys.argv[1]).convert('RGBA')
im.save(out/'Resources/Mosaic.icns',format='ICNS')
slices=[Path(p).read_bytes() for p in sys.argv[2:]]
data=bytearray(16384)
struct.pack_into('>II',data,0,0xcafebabe,len(slices))
for i,s in enumerate(slices):
    magic,cpu,sub=struct.unpack_from('<III',s)
    assert magic==0xfeedfacf
    data.extend(bytes(-len(data)%16384))
    struct.pack_into('>IIIII',data,8+20*i,cpu,sub,len(data),len(s),14)
    data.extend(s)
binary=out/'MacOS/Mosaic'
binary.write_bytes(data)
binary.chmod(0o755)
