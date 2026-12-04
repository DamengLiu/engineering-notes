# import  os
# print( os.path.abspath('..'))
# print( os.path.exists('/Study'))
# print( os.path.isdir('/Develop'))
# Path = os.path.join('/tmp/a/','b/c/e/f')
#
from pathlib import Path
p = Path('')
print ( p.resolve())
print ( p.is_dir())


f = Path(__file__)           # 本脚本自己，与运行目录无关
print(f.resolve())
print(f.is_dir())            # False
print(f.is_file())           # True